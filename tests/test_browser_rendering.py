"""Offline unit tests for the opt-in browser-rendering path.

These tests never launch a real browser: they substitute a fake session that
returns synthetic "JavaScript-rendered" HTML, which is exactly what the static
fetcher cannot see for the sparse fixture.
"""

import json
from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import run_docs
from tocmancer.core.errors import FailureCode
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse
from tocmancer.web.render import RenderedPage
from tocmancer.web.robots import parse_robots_policy

SPARSE_HTML = """
<!doctype html>
<html data-theme="light">
<body><div id="__docusaurus"></div><script src="/runtime.js"></script></body>
</html>
"""


class FakeFetcher:
    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "FakeFetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str) -> FetchResponse:
        return FetchResponse(
            url=url,
            text=SPARSE_HTML,
            record=FetchRecord(url=url, status_code=200, final_url=url),
            headers={},
        )


def rendered_html(url: str) -> str:
    page_name = "Intro" if url.endswith("intro.html") else "Index"
    links = (
        '<a href="intro.html">Intro</a><a href="private/internal.html">Private</a>'
        if page_name == "Index"
        else ""
    )
    prose = "Rendered documentation text with enough static words for extraction confidence. " * 20
    return f"""
    <!doctype html>
    <html data-theme="light">
      <body>
        <nav class="theme-doc-sidebar-container">{links}</nav>
        <main><article><div class="theme-doc-markdown">
          <h1>{page_name}</h1>
          <p>{prose}</p>
        </div></article></main>
      </body>
    </html>
    """


class FakeBrowserSession:
    instances: list["FakeBrowserSession"] = []

    def __init__(self, *, timeout: float, **kwargs: object) -> None:
        self.timeout = timeout
        self.rendered_urls: list[str] = []
        self.blocked_downloads: list[str] = []
        self.closed = False
        FakeBrowserSession.instances.append(self)

    def __enter__(self) -> "FakeBrowserSession":
        return self

    def __exit__(self, *_: object) -> None:
        self.closed = True

    def render(self, url: str) -> RenderedPage:
        self.rendered_urls.append(url)
        if url.endswith("intro.html"):
            self.blocked_downloads.append("https://example.test/docs/archive.zip")
        return RenderedPage(
            url=url,
            final_url=url,
            html=rendered_html(url),
            status_code=200,
            elapsed_seconds=0.01,
            blocked_downloads=[],
        )


def _patch_browser(monkeypatch: object) -> None:
    FakeBrowserSession.instances = []
    monkeypatch.setattr(app_module, "Fetcher", FakeFetcher)
    monkeypatch.setattr(app_module, "BrowserSession", FakeBrowserSession)
    monkeypatch.setattr(app_module, "is_browser_rendering_available", lambda: True)


def test_docs_render_js_uses_browser_html(monkeypatch: object, tmp_path: Path) -> None:
    _patch_browser(monkeypatch)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="jsonl",
        out_dir=tmp_path,
        name="rendered",
        max_pages=5,
        delay=0,
        timeout=5,
        ignore_robots=True,
        render_js=True,
        all_pages=True,
        force=True,
    )

    assert result.ok
    assert result.artifacts[0].path.exists()
    assert "Rendered documentation text" in result.artifacts[0].path.read_text(encoding="utf-8")
    assert result.summary["discovered_page_count"] == 3


def test_docs_render_js_reuses_one_browser_session(monkeypatch: object, tmp_path: Path) -> None:
    _patch_browser(monkeypatch)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="rendered",
        max_pages=5,
        delay=0,
        timeout=5,
        ignore_robots=True,
        render_js=True,
        all_pages=True,
        force=True,
    )

    assert result.ok
    assert len(FakeBrowserSession.instances) == 1
    session = FakeBrowserSession.instances[0]
    assert len(session.rendered_urls) == 3
    assert session.closed


def test_docs_render_js_records_blocked_downloads(monkeypatch: object, tmp_path: Path) -> None:
    _patch_browser(monkeypatch)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="rendered",
        max_pages=5,
        delay=0,
        timeout=5,
        ignore_robots=True,
        render_js=True,
        all_pages=True,
        force=True,
    )

    assert result.ok
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    blocked = [item for item in manifest["skipped"] if item.get("code") == "DOWNLOAD_BLOCKED"]
    assert blocked
    assert blocked[0]["source"].endswith("archive.zip")


def test_docs_render_js_respects_robots_per_page(monkeypatch: object, tmp_path: Path) -> None:
    _patch_browser(monkeypatch)
    policy = parse_robots_policy(
        "User-agent: *\nDisallow: /docs/private/\n",
        robots_url="https://example.test/robots.txt",
    )
    monkeypatch.setattr(app_module, "load_robots_policy", lambda url, *, timeout: policy)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="rendered",
        max_pages=5,
        delay=0,
        timeout=5,
        ignore_robots=False,
        render_js=True,
        all_pages=True,
        force=True,
    )

    assert result.ok
    session = FakeBrowserSession.instances[0]
    assert not any("private" in url for url in session.rendered_urls)
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    robots_skips = [
        item
        for item in manifest["skipped"]
        if item.get("code") == FailureCode.ROBOTS_DISALLOWED.value
    ]
    assert len(robots_skips) == 1
    assert "private" in robots_skips[0]["source"]


def test_docs_render_js_without_playwright_fails_early(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", FakeFetcher)
    monkeypatch.setattr(app_module, "is_browser_rendering_available", lambda: False)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="rendered",
        max_pages=5,
        delay=0,
        timeout=5,
        ignore_robots=True,
        render_js=True,
        all_pages=True,
    )

    assert not result.ok
    assert result.failure_code == FailureCode.JS_RENDER_REQUIRED
    assert "Playwright is not installed" in result.message
