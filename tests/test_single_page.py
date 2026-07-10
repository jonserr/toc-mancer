"""Docs mode crawls the whole section by default; --single compiles one URL."""

import json
from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import run_docs
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse

PROSE = "Static documentation text with plenty of extractable words for the compiler. " * 20

INDEX_HTML = f"""
<!doctype html>
<html>
  <body>
    <div class="sidebar">
      <a href="guide.html">Guide</a>
      <a href="api.html">API</a>
    </div>
    <main><h1>Index Page</h1><p>{PROSE}</p></main>
  </body>
</html>
"""

PAGE_HTML = (
    f"<!doctype html><html><body><main><h1>Other Page</h1><p>{PROSE}</p></main></body></html>"
)


class CountingFetcher:
    fetched: list[str] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "CountingFetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str) -> FetchResponse:
        CountingFetcher.fetched.append(url)
        text = INDEX_HTML if url.endswith("index.html") else PAGE_HTML
        return FetchResponse(
            url=url,
            text=text,
            record=FetchRecord(url=url, status_code=200, final_url=url),
            headers={},
        )


def _run(tmp_path: Path, *, all_pages: bool):
    CountingFetcher.fetched = []
    return run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="single",
        max_pages=10,
        delay=0,
        timeout=5,
        ignore_robots=True,
        all_pages=all_pages,
    )


def test_default_compiles_only_the_given_url(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", CountingFetcher)

    result = _run(tmp_path, all_pages=False)

    assert result.ok
    assert CountingFetcher.fetched == ["https://example.test/docs/index.html"]
    assert result.summary["discovered_page_count"] == 1
    text = result.artifacts[0].path.read_text(encoding="utf-8")
    assert "Index Page" in text
    assert "Other Page" not in text
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["discovery"]["method"] == "single-page"
    assert manifest["options"]["all"] is False


def test_all_flag_crawls_the_docs_section(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", CountingFetcher)

    result = _run(tmp_path, all_pages=True)

    assert result.ok
    assert result.summary["discovered_page_count"] == 3
    assert len(CountingFetcher.fetched) == 3
    text = result.artifacts[0].path.read_text(encoding="utf-8")
    assert "Index Page" in text
    assert "Other Page" in text
