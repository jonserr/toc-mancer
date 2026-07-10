# toc-mancer

`tocmancer` compiles hosted documentation sites and local folders of readable files into consolidated offline artifacts (`md`, `txt`, `html`, `jsonl`, `pdf`) for reading, archival, RAG ingestion, or local knowledge-base preparation. It can help you to save locally online-only multi-page documentation pages from sites that do not have a full offline download bundle into one document as well as combine documentation with your own files.

```text
Fast static extraction first.
Explicit failure second.
Heavy rendering only when explicitly requested.
```

It is not a generic web scraper. Hosted mode stays on the same host and path prefix, checks `robots.txt` for every page, uses a clear User-Agent, and stops with diagnostics instead of writing output it cannot vouch for.

## What It's For

Most documentation sites (Sphinx, MkDocs, Docusaurus, and friends) publish hundreds of separate HTML pages with no "download everything as one file" button. `tocmancer` gives you that button: point it at any page in a documentation section and it walks the section's table of contents and produces one offline document — a PDF for reading, Markdown/JSONL for RAG pipelines and knowledge bases.

```bash
make toc ARGS='docs "https://ml-explore.github.io/mlx/build/html/index.html" --format pdf --out ./out --name mlx'
make toc ARGS='docs "https://pandas.pydata.org/docs/user_guide/index.html" --format md --out ./out --name pandas-user-guide'
make toc ARGS='docs "https://fastapi.tiangolo.com/" --format md --out ./out --name fastapi'
make toc ARGS='docs "https://duckdb.org/docs/current/" --format md --out ./out --name duckdb'
make toc ARGS='docs "https://docs.seqera.io/nextflow/overview" --format md --out ./out --name nextflow'
make toc ARGS='docs "https://fastapi.tiangolo.com/tutorial/" --format pdf --out ./out --name fastapi-tutorial'
make toc ARGS='docs "https://docs.astral.sh/uv/" --format jsonl --out ./out --name uv'
make toc ARGS='docs "https://docs.docker.com/get-started/" --format md --out ./out --name docker-get-started'
```

The same pattern works for PyTorch tutorials, Kubernetes concepts, Polars and pydantic guides, Hugging Face Transformers docs, GATK articles, and similar sites. The starting URL defines the crawl scope: `.../mlx/build/html/index.html` compiles everything under `/mlx/build/html/`, while `.../tutorial/` stays inside the tutorial. For very large sites, shape the output with `--max-pages`, `--include`, and `--exclude`; for JavaScript-rendered docs add `--render-js`. If a site's structure defeats reliable extraction, `tocmancer` says so and exits with a failure code instead of writing a hollow document.

## Quick Start (Docker)

Docker is the only prerequisite. Use the Make targets for setup, demos, tests, and normal CLI usage; the Makefile handles image builds and container mounts.

```bash
# Build the production image with PDF and Chromium support
make docker-build

# Generate synthetic intake and compile it to Markdown, JSONL, PDF, and a manifest
make demo

# Compile the whole documentation section into one document (default)
make toc ARGS='docs "https://ml-explore.github.io/mlx/build/html/index.html" --format pdf --out ./out --name mlx'

# Compile just one page instead
make toc ARGS='docs "https://ml-explore.github.io/mlx/build/html/usage/quick_start.html" --single --format md --out ./out --name mlx-quick-start'

# Compile a local folder of readable files
make toc ARGS='corpus ./intake --out ./out --name my-corpus'
```

The same image handles JavaScript-heavy documentation when `--render-js` is passed:

```bash
make toc ARGS='docs "https://example.com/docs/" --render-js --format md --out ./out --name rendered-docs'
```

The repository deliberately has no host-Python setup path. Docker is the only runtime and development prerequisite. Run the complete deployment gate with:

```bash
make verify  # format check + lint + tests + doctor + PDF demo + real Chromium smoke
```

You can then test your own URL or files. For example, this saves the first 30 discovered pages of the MLX documentation:

```bash
make toc ARGS='docs "https://ml-explore.github.io/mlx/build/html/index.html" --max-pages 30 --format pdf --out ./out --name mlx'
```

## Commands

| Command | Purpose |
| --- | --- |
| `tocmancer docs <URL>` | Compile the whole documentation section into one document (`--single` for one page) |
| `tocmancer corpus <INPUT_FOLDER>` | Compile a local folder of readable files |
| `tocmancer recipes list\|show\|run <NAME>` | List, inspect, or run a built-in documentation recipe |
| `tocmancer batch <SITES.yaml>` | Compile many sites (local executor, or Kubernetes YAML with `--dry-run`) |
| `tocmancer inspect <URL>` | Report detected adapter, discovery method, sample URLs, JS-rendering evidence |
| `tocmancer doctor-url <URL>` | Bounded preflight: robots, sitemap, framework, extraction viability, recommended command |
| `tocmancer report <URL>` | Print confidence signals for a site |
| `tocmancer inspect-output <FILE>` | Report headings, code blocks, tables, and internal-link health of an artifact |
| `tocmancer diff <OLD> <NEW> --format text\|json\|html` | Compare two manifests (added/removed/changed pages, headings, confidence) |
| `tocmancer verify <MANIFEST>` | Check that output files still exist and match the manifest's recorded hashes |
| `tocmancer cache stats\|prune` | Summarize or clear the incremental crawl cache (`prune --older-than 30d`) |
| `tocmancer doctor` | Exercise and report bundled PDF, Chromium, and SQLite capabilities |

### Hosted documentation (`docs`)

`docs` starts at the URL you give it, discovers the documentation section's pages (same host, same path prefix, up to `--max-pages`), and compiles them into one consolidated document. Pass `--single` to compile exactly that one URL instead.

```bash
make toc ARGS='docs "<URL>" --format md --out ./out --name docs --max-pages 300'
make toc ARGS='docs --help'
```

Common options include `--format`, `--out`, `--name`, `--single`, `--max-pages`, `--delay`, `--timeout`, `--include`, `--exclude`, `--config`, `--no-images`, `--ignore-robots`, `--render-js`, `--force`, `--quiet`, and `--verbose`.

More examples:

```bash
# Whole docs section -> one consolidated document (default)
make toc ARGS='docs "https://fastapi.tiangolo.com/" --format md --out ./out --name fastapi'

# One page -> one document
make toc ARGS='docs "https://pandas.pydata.org/docs/user_guide/indexing.html" --single --format md --out ./out --name pandas-indexing'
```

While running, progress is reported line by line on stderr (robots check, discovery, a `[n/total]` counter per page, writing); `--quiet` suppresses it. On success the exact output location is printed:

```text
OK docs: Compiled 42 documentation pages.
Created (md): /path/to/out/fastapi_2026-07-05_2101.md
Manifest: /path/to/out/fastapi_2026-07-05_2101_manifest.json
Confidence: 0.912
```

Selector config example (`--config selectors.yaml`):

```yaml
site:
  include:
    - "/docs/"
  exclude:
    - "/blog/"
    - "/changelog/"

selectors:
  toc:
    - "nav[aria-label='Documentation'] a"
    - ".sidebar a"
  content:
    - "main"
    - "article"
    - ".theme-doc-markdown"
```

### Local corpus (`corpus`)

```bash
make toc ARGS='corpus ./intake --out ./out --name project-docs'
make toc ARGS='corpus ./intake --out ./out --name project-docs --format md --format pdf'
```

Corpus mode defaults to `md`, `txt`, and `jsonl`; `--format` (repeatable) selects any of `md`, `txt`, `html`, `jsonl`, `pdf`. Every run also writes a manifest:

```text
<name>_YYYY-MM-DD_HHMM.md
<name>_YYYY-MM-DD_HHMM.txt
<name>_YYYY-MM-DD_HHMM.jsonl
<name>_YYYY-MM-DD_HHMM_manifest.json
```

JSONL records are RAG-ready:

```json
{"source":"notes/install.md","type":"markdown","title":"Install Notes","section":"Install Notes","text":"...","content_hash":"sha256:..."}
```

### RAG export profiles and chunking

For richer RAG/knowledge-base records, add a profile to `jsonl` or `search-index` output. Profiles emit consistent per-chunk metadata (stable IDs, source URL, section path, token count, adapter, retrieval time); the plain `jsonl` format stays simple and stable.

```bash
make toc ARGS='docs "<URL>" --format jsonl --rag-profile openai --chunk-strategy heading'
make toc ARGS='docs "<URL>" --format search-index --name docs'
```

Profiles: `openai`, `langchain`, `llamaindex`, `chroma`, `qdrant`. Chunk strategies: `heading` (default), `token-window`, `code-aware` (code blocks are kept intact where possible).

### Recipes (`recipes`)

Recipes are named, version-controlled crawl presets (scope + selectors + adapter) for common documentation sites, so you don't have to remember include/exclude rules.

```bash
make toc ARGS='recipes list'
make toc ARGS='recipes show fastapi'
make toc ARGS='recipes run mlx --format pdf --out ./out'
```

Built-ins include `mlx`, `fastapi`, `docker`, `kubernetes`, `uv`, `polars`, `duckdb`, `nextflow`, `transformers`, and `gatk`. Recipe files are plain YAML (`src/tocmancer/recipes/data/`).

### Caching and resume (`--cache`, `--resume`)

```bash
make toc ARGS='docs "<URL>" --format md --cache'
make toc ARGS='docs "<URL>" --format md --cache --resume'
make toc ARGS='cache stats'
make toc ARGS='cache prune --older-than 30d'
```

The cache records canonical URL, HTTP status, ETag/Last-Modified, timestamps, raw and extracted hashes, adapter, and any failure code, keyed by URL hash under `~/.cache/tocmancer` (override with `--cache-dir`).

### Batch (`batch`)

Compile many sites from one file. The local executor runs sequentially; the Kubernetes executor is dry-run only and emits standard manifests for you to review and apply — it never contacts a cluster.

```bash
make toc ARGS='batch ./sites.yaml --executor local --out ./out'
make toc ARGS='batch ./sites.yaml --executor local --dry-run'
make toc ARGS='batch ./sites.yaml --executor kubernetes --dry-run'
```

```yaml
# sites.yaml
sites:
  - name: mlx
    url: https://ml-explore.github.io/mlx/build/html/index.html
    format: md
  - name: uv
    url: https://docs.astral.sh/uv/
    format: jsonl
    exclude: ["/uv/reference/"]
```

### Preflight, inspection, and verification

```bash
make toc ARGS='doctor-url "https://example.com/docs/"'
make toc ARGS='inspect-output ./out/docs.md'
make toc ARGS='diff old_manifest.json new_manifest.json --format html --out ./out/diff.html'
make toc ARGS='verify ./out/docs_manifest.json'
```

`verify` exits non-zero if any output file is missing or modified, or if the manifest's own hash no longer matches — so generated artifacts are reproducible and tamper-evident.

### Structured logs (`--log-format`)

```bash
make toc ARGS='docs "<URL>" --format md --log-format json'
```

JSON mode emits one object per lifecycle event (`crawl_started`, `robots_checked`, `page_discovered`, `page_fetched`, `page_extracted`, `page_skipped`, `output_written`, `crawl_finished`), each with a timestamp — handy for piping into log processors. `text` (default) stays quiet and defers to the human-readable progress reporter.

### Browser rendering (`--render-js`)

`--render-js` uses the Playwright/Chromium runtime bundled in `toc-mancer:latest`. Static HTTP extraction remains the default because it is faster and more reproducible; rendering is an explicit per-run choice. Without `--render-js`, sparse client-rendered HTML still fails clearly with `JS_RENDER_REQUIRED` rather than producing an unreliable artifact.

Rendering keeps the same crawler discipline as static mode:

- one headless Chromium session is reused for the whole crawl, with the same clear User-Agent;
- `robots.txt` is checked per page unless `--ignore-robots` is used;
- discovery, same-host/same-prefix boundaries, `--include`/`--exclude`, and `--max-pages` apply unchanged;
- a page whose rendered navigation leaves the starting host is dropped and recorded as an error;
- file downloads are refused and recorded in the manifest as skipped items with code `DOWNLOAD_BLOCKED`;
- media everywhere, plus cross-host images and fonts, are not loaded; CSS/JS/XHR stay allowed so CDN-hosted documentation bundles still render;
- popup windows are closed immediately;
- no attempt is made to bypass bot protections; a site that blocks headless browsers fails explicitly.

Rendered subresources are used only to produce the DOM; they are not downloaded or archived as assets. The browser path is covered by mocked rendered fixtures plus a real-Chromium smoke test against a synthetic localhost site. No public website is contacted (`make browser-smoke`).

## Supported Inputs (corpus mode)

| Category | Extensions |
| --- | --- |
| Plain text | `.txt`, `.md`, `.rst`, `.adoc`, `.log` |
| Web/document text | `.html`, `.htm`, `.xml` |
| Structured text | `.json`, `.jsonl`, `.yaml`, `.yml`, `.toml`, `.csv`, `.tsv` |
| Developer files | `.py`, `.r`, `.sh`, `.bash`, `.zsh`, `.js`, `.ts`, `.tsx`, `.jsx`, `.java`, `.cpp`, `.c`, `.h`, `.hpp`, `.go`, `.rs`, `.sql`, `.ini`, `.cfg` |
| Notebooks | `.ipynb` |
| Office/document | `.pdf` (text layer only), `.docx`, `.xlsx`, `.xlsm` |

Unsupported by default (recorded as skipped, never silently guessed): images (`.png`, `.jpg`, `.jpeg`, `.tiff`, `.webp`), scanned PDFs without embedded text, legacy Office formats (`.doc`, `.xls`, `.ppt`), media (`.mp3`, `.mp4`, `.mov`, `.wav`), and archives (`.zip`, `.tar`, `.gz`). OCR is intentionally not implemented.

## Reliability

Before writing hosted-docs output, `tocmancer` scores confidence from discovery, fetch, extraction, and output-quality signals: discovered page count and duplicate URL ratio, same-prefix compliance, table-of-contents confidence, sitemap fallback status, fetch success rate and status distribution, timeouts and redirects, extracted character count, headings, code blocks, title consistency, nav/footer contamination, output non-emptiness, manifest completeness, and content hashes.

```text
confidence >= 0.80  write output
confidence <  0.80  stop with diagnostics
```

Hosted mode also stops with `PARTIAL_FAILURE` when more than 25% of discovered pages fail to fetch or extract, and attributes an empty crawl to `HTTP_FORBIDDEN` or `HTTP_RATE_LIMITED` when the site answered mostly with 403 or with 429. Use `--force` only when you intentionally want an artifact despite low confidence or partial failures.

### Failure and exit codes

| Failure code | Exit code | Meaning |
| --- | --- | --- |
| — | 0 | Success |
| `ROBOTS_DISALLOWED` | 10 | robots.txt disallows the start URL |
| `HTTP_FORBIDDEN` | 11 | Site answered with HTTP 403 |
| `HTTP_RATE_LIMITED` | 12 | Site answered with HTTP 429 |
| `DISCOVERY_FAILED` | 20 | No documentation URLs found (or start URL redirected off-host) |
| `EXTRACTION_FAILED` | 21 | No extractable content, or an output writer failed |
| `LOW_CONFIDENCE` | 22 | Confidence below 0.80 without `--force` |
| `JS_RENDER_REQUIRED` | 30 | JavaScript rendering needed or the browser path failed |
| `UNSUPPORTED_LOCAL_INPUT` | 40 | No supported local input produced readable text |
| `PARTIAL_FAILURE` | 50 | Too many pages/files failed without `--force` |

## Crawler Safety Defaults

Hosted mode removes URL fragments, resolves relative links, deduplicates URLs, and stays on the same host and path prefix; `--single` skips crawling entirely. Pages that redirect off the starting host are dropped and recorded as errors. `robots.txt` is fetched once and every page URL is checked against it unless `--ignore-robots` is used; disallowed pages appear in the manifest as skipped with code `ROBOTS_DISALLOWED`. All skipped URLs and fetch/extraction errors are recorded in the manifest. Likely JavaScript-rendered documentation fails with `JS_RENDER_REQUIRED` unless rendering is explicitly requested. The production image includes Playwright/Chromium and WeasyPrint, but deliberately excludes Selenium, OCR, LibreOffice, and Pandoc.

## Development

The whole workflow is containerized. Docker is the only requirement; no host Python, virtual environment, Ruff, pytest, WeasyPrint, Playwright, or Chromium installation is used. One command runs the full gate:

```bash
make verify
```

`make verify` expands to exactly the standard verification steps, each in Docker:

```bash
make docker-check          # production runtime + Ruff/pytest in Docker
make docker-doctor         # exercise bundled PDF, Chromium, and SQLite FTS5
make docker-demo           # compile synthetic intake to Markdown, JSONL, and PDF
make docker-browser-smoke  # render a synthetic localhost JS documentation site
```

Useful focused checks are also available through Make:

```bash
make check
make test
make lint
make format
make clean
```

| Target | What it does |
| --- | --- |
| `make verify` | Full containerized gate: format, lint, tests, doctor, PDF demo, and Chromium smoke |
| `make docker-check` | `ruff format --check` + `ruff check` + `pytest` inside Docker |
| `make docker-build` | Build the full production image |
| `make docker-doctor` | Build and verify production-image capabilities |
| `make docker-demo` / `make demo` | Compile the synthetic corpus in Docker (outputs to `out/demo/`) |
| `make docker-smoke` | Run doctor, PDF corpus demo, and browser smoke |
| `make docker-browser-smoke` / `make browser-smoke` | Run JS rendering with bundled Chromium |
| `make check` / `make test` / `make lint` / `make format` | Run each development workflow inside Docker |
| `make toc ARGS='docs "<URL>" ...'` | Build the image if needed and run the containerized CLI |
| `make clean` | Remove generated outputs (`out/`, `build/`, `dist/`) and test caches |

Tests are offline and deterministic. The browser test serves a synthetic site on localhost and is required to pass in the check image, proving that the production Chromium installation is usable without contacting a public website.

## Architecture

Two inputs — a hosted docs URL or a local folder — feed one pipeline that only writes output it can vouch for, then records provenance in a manifest that every downstream report reads.

```mermaid
flowchart TD
    Docs["docs &lt;URL&gt;<br/>hosted documentation"] --> Crawl["crawl (web/)<br/>robots &rarr; fetch &rarr; adapters &rarr; extract"]
    Corpus["corpus &lt;folder&gt;<br/>local files"] --> Scan["scan + parse (local/)"]

    Crawl --> Gate{"confidence<br/>&ge; 0.80?"}
    Scan --> Gate

    Gate -->|yes| Out["writers: md / txt / html / jsonl / pdf<br/>+ RAG jsonl / SQLite search index"]
    Gate -->|"no (unless --force)"| Fail["stop:<br/>explicit failure code"]

    Out --> Manifest["manifest<br/>+ provenance hashes"]
    Manifest --> Reports["inspect-output &middot; diff &middot; verify"]
```

## Project Structure

```text
toc-mancer/
├── Dockerfile             # production + check stages (PDF and Chromium included)
├── .dockerignore          # shared build-context excludes (root context)
├── compose.yml            # production and check-stage orchestration
├── tocmancer-docker       # run the CLI from Docker
├── Makefile
├── pyproject.toml
├── README.md
├── docker/
│   └── README.md          # image and stage reference
├── scripts/               # demo intake generator, browser smoke test
├── src/tocmancer/
│   ├── cli.py             # Typer CLI
│   ├── app.py             # orchestration
│   ├── core/              # models, failure codes, limits, hashing, events
│   ├── web/               # discovery, adapters, fetching, robots, extraction, rendering
│   ├── local/             # corpus scanner and file parsers
│   ├── output/            # md/txt/html/jsonl/pdf writers, RAG, search index, manifests
│   ├── reports/           # inspect, quality, diff, verify
│   ├── recipes/           # recipe registry + built-in YAML presets (data/)
│   ├── batch/             # local + Kubernetes batch executors
│   └── cache/             # incremental crawl cache
└── tests/                 # offline fixtures + test suite
```

## Known Limitations

- Browser rendering and PDF output are included in the production image. Only Chromium's headless shell is installed, but the image is still larger than a static-only Python image.
- Browser rendering is opt-in (`--render-js`); static mode reports `JS_RENDER_REQUIRED` instead of launching Chromium automatically.
- Browser rendering produces text artifacts only; rendered page assets (images, downloads, media) are never saved, and per-request byte caps are not enforced beyond timeouts and resource-type blocking.
- The incremental cache (`~/.cache/tocmancer`) is populated only when `--cache`/`--resume` is used; without them each run fetches fresh.
- The Kubernetes batch executor is dry-run only: it emits manifests to review and apply, and never contacts a cluster.
- Hosted discovery adapters are intentionally conservative and will improve over time.
- Tests use offline fixtures plus a localhost-only browser smoke test; they do not prove behavior against live websites.

## License

MIT License. See [LICENSE](LICENSE).
