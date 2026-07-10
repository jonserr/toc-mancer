# Docker image

`toc-mancer` has one production image. The root [`Dockerfile`](../Dockerfile) installs the static compiler, WeasyPrint PDF support, and Playwright with Chromium's headless shell. JavaScript rendering is present in the image but remains opt-in with `--render-js`; OCR, Selenium, LibreOffice, and Pandoc are not installed.

The same Dockerfile also exposes a `checks` stage. It derives from the production runtime and adds Ruff, pytest, and the offline fixtures, so development checks exercise the same PDF and browser stack that ships.

## Build

```bash
# Production image (default target)
docker build -t toc-mancer:latest .

# Development/check image
docker build --target checks -t toc-mancer:dev .
```

The corresponding commands are `make docker-build`, `make docker-check`, and `make verify`.

## Run

```bash
docker run --rm toc-mancer:latest tocmancer doctor

docker run --rm -v "$PWD:/work" -w /work toc-mancer:latest \
  tocmancer docs "<URL>" --format md --out ./out --name docs

docker run --rm -v "$PWD:/work" -w /work toc-mancer:latest \
  tocmancer docs "<URL>" --render-js --format pdf --out ./out --name rendered-docs
```

[`compose.yml`](../compose.yml) provides matching `tocmancer` and `check` services. All image builds use the repository root as their build context and honor the root [`.dockerignore`](../.dockerignore).
