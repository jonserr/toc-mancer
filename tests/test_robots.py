"""Offline tests for robots.txt policy handling."""

from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import run_docs
from tocmancer.core.errors import FailureCode
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse
from tocmancer.web.robots import RobotsPolicy, parse_robots_policy

PROSE = "Static documentation text with plenty of extractable words for the compiler. " * 20

INDEX_HTML = f"""
<!doctype html>
<html>
  <body>
    <div class="sidebar">
      <a href="guide.html">Guide</a>
      <a href="private/internal.html">Internal</a>
    </div>
    <main><h1>Index</h1><p>{PROSE}</p></main>
  </body>
</html>
"""

PAGE_HTML = f"<!doctype html><html><body><main><h1>Guide</h1><p>{PROSE}</p></main></body></html>"


class StaticFetcher:
    fetched: list[str] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "StaticFetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str) -> FetchResponse:
        StaticFetcher.fetched.append(url)
        text = INDEX_HTML if url.endswith("index.html") else PAGE_HTML
        return FetchResponse(
            url=url,
            text=text,
            record=FetchRecord(url=url, status_code=200, final_url=url),
            headers={},
        )


def test_parse_robots_policy_allows_and_denies() -> None:
    policy = parse_robots_policy(
        "User-agent: *\nDisallow: /docs/private/\n",
        robots_url="https://example.test/robots.txt",
    )
    assert policy.allows("https://example.test/docs/guide.html")
    assert not policy.allows("https://example.test/docs/private/internal.html")


def test_robots_401_denies_everything() -> None:
    policy = RobotsPolicy(robots_url="https://example.test/robots.txt", deny_all=True)
    assert not policy.allows("https://example.test/docs/index.html")


def test_missing_robots_allows_everything() -> None:
    policy = RobotsPolicy(robots_url="https://example.test/robots.txt", status_code=404)
    assert policy.allows("https://example.test/docs/anything.html")


def test_static_crawl_skips_robots_disallowed_pages(monkeypatch: object, tmp_path: Path) -> None:
    StaticFetcher.fetched = []
    monkeypatch.setattr(app_module, "Fetcher", StaticFetcher)
    policy = parse_robots_policy(
        "User-agent: *\nDisallow: /docs/private/\n",
        robots_url="https://example.test/robots.txt",
    )
    monkeypatch.setattr(app_module, "load_robots_policy", lambda url, *, timeout: policy)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="robots",
        max_pages=10,
        delay=0,
        timeout=5,
        all_pages=True,
        force=True,
    )

    assert result.ok
    assert not any("private" in url for url in StaticFetcher.fetched)


def test_robots_disallowed_start_url_fails_with_code(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(app_module, "Fetcher", StaticFetcher)
    policy = parse_robots_policy(
        "User-agent: *\nDisallow: /\n",
        robots_url="https://example.test/robots.txt",
    )
    monkeypatch.setattr(app_module, "load_robots_policy", lambda url, *, timeout: policy)

    result = run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="robots",
        max_pages=10,
        delay=0,
        timeout=5,
    )

    assert not result.ok
    assert result.failure_code == FailureCode.ROBOTS_DISALLOWED
