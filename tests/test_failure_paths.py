"""Offline tests for explicit failure attribution in hosted-docs mode."""

from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import run_docs
from tocmancer.core.errors import FailureCode
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse

PROSE = "Static documentation text with plenty of extractable words for the compiler. " * 20

EMPTY_INDEX = """
<!doctype html>
<html>
  <body>
    <div class="sidebar">
      <a href="p1.html"></a>
      <a href="p2.html"></a>
      <a href="p3.html"></a>
    </div>
  </body>
</html>
"""

RICH_INDEX = f"""
<!doctype html>
<html>
  <body>
    <div class="sidebar">
      <a href="p1.html">One</a>
      <a href="p2.html">Two</a>
      <a href="p3.html">Three</a>
    </div>
    <main><h1>Index</h1><p>{PROSE}</p></main>
  </body>
</html>
"""

PAGE_HTML = f"<!doctype html><html><body><main><h1>Page</h1><p>{PROSE}</p></main></body></html>"


class MappedFetcher:
    """Serves responses from a class-level url -> (status, text, final_url) map."""

    responses: dict[str, tuple[int, str, str | None]] = {}

    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "MappedFetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str) -> FetchResponse:
        status, text, final_url = MappedFetcher.responses.get(url, (404, "", None))
        return FetchResponse(
            url=final_url or url,
            text=text,
            record=FetchRecord(url=url, status_code=status, final_url=final_url or url),
            headers={},
        )


def _run(tmp_path: Path, *, force: bool = False):
    return run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="failures",
        max_pages=10,
        delay=0,
        timeout=5,
        ignore_robots=True,
        all_pages=True,
        force=force,
    )


def test_forbidden_majority_yields_http_forbidden(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", MappedFetcher)
    MappedFetcher.responses = {
        "https://example.test/docs/index.html": (200, EMPTY_INDEX, None),
        "https://example.test/docs/p1.html": (403, "", None),
        "https://example.test/docs/p2.html": (403, "", None),
        "https://example.test/docs/p3.html": (403, "", None),
    }

    result = _run(tmp_path)

    assert not result.ok
    assert result.failure_code == FailureCode.HTTP_FORBIDDEN


def test_rate_limited_crawl_yields_http_rate_limited(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", MappedFetcher)
    MappedFetcher.responses = {
        "https://example.test/docs/index.html": (200, EMPTY_INDEX, None),
        "https://example.test/docs/p1.html": (429, "", None),
        "https://example.test/docs/p2.html": (404, "", None),
        "https://example.test/docs/p3.html": (404, "", None),
    }

    result = _run(tmp_path)

    assert not result.ok
    assert result.failure_code == FailureCode.HTTP_RATE_LIMITED


def test_high_error_ratio_yields_partial_failure(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", MappedFetcher)
    MappedFetcher.responses = {
        "https://example.test/docs/index.html": (200, RICH_INDEX, None),
        "https://example.test/docs/p1.html": (200, PAGE_HTML, None),
        "https://example.test/docs/p2.html": (404, "", None),
        "https://example.test/docs/p3.html": (404, "", None),
    }

    result = _run(tmp_path)
    assert not result.ok
    assert result.failure_code == FailureCode.PARTIAL_FAILURE

    forced = _run(tmp_path, force=True)
    assert forced.ok
    assert forced.artifacts[0].path.exists()


def test_off_host_redirect_is_recorded_and_dropped(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", MappedFetcher)
    MappedFetcher.responses = {
        "https://example.test/docs/index.html": (200, RICH_INDEX, None),
        "https://example.test/docs/p1.html": (200, PAGE_HTML, None),
        "https://example.test/docs/p2.html": (200, PAGE_HTML, None),
        "https://example.test/docs/p3.html": (
            200,
            PAGE_HTML,
            "https://elsewhere.test/docs/p3.html",
        ),
    }

    result = _run(tmp_path, force=True)

    assert result.ok
    import json

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    off_host = [error for error in manifest["errors"] if error.get("type") == "OffHostRedirect"]
    assert len(off_host) == 1
    assert "elsewhere.test" not in result.artifacts[0].path.read_text(encoding="utf-8")


def test_start_url_off_host_redirect_fails(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", MappedFetcher)
    MappedFetcher.responses = {
        "https://example.test/docs/index.html": (
            200,
            RICH_INDEX,
            "https://elsewhere.test/docs/index.html",
        ),
    }

    result = _run(tmp_path)

    assert not result.ok
    assert result.failure_code == FailureCode.DISCOVERY_FAILED
    assert "redirected off its host" in result.message
