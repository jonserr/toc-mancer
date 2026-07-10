"""doctor-url preflight: bounded diagnosis over synthetic responses."""

from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import doctor_url
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse
from tocmancer.web.robots import parse_robots_policy

PROSE = "Readable documentation prose with plenty of words to extract. " * 20

INDEX_HTML = f"""
<!doctype html>
<html>
  <body>
    <nav class="sidebar">
      <a href="guide.html">Guide</a>
      <a href="api.html">API</a>
    </nav>
    <div role="main"><h1>Index</h1><p>{PROSE}</p></div>
  </body>
</html>
"""


class DoctorFetcher:
    calls: list[str] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "DoctorFetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str, **_: object) -> FetchResponse:
        DoctorFetcher.calls.append(url)
        if url.endswith("/sitemap.xml"):
            return FetchResponse(
                url=url,
                text="",
                record=FetchRecord(url=url, status_code=404, final_url=url),
                headers={},
            )
        return FetchResponse(
            url=url,
            text=INDEX_HTML,
            record=FetchRecord(url=url, status_code=200, final_url=url),
            headers={},
        )


def _patch(monkeypatch: object) -> None:
    DoctorFetcher.calls = []
    monkeypatch.setattr(app_module, "Fetcher", DoctorFetcher)
    monkeypatch.setattr(
        app_module,
        "load_robots_policy",
        lambda url, *, timeout: parse_robots_policy("", robots_url=f"{url}/robots.txt"),
    )


def test_doctor_url_reports_framework_and_command(monkeypatch: object) -> None:
    _patch(monkeypatch)
    report = doctor_url("https://example.test/docs/index.html", timeout=5)
    assert report["adapter"]
    assert report["robots"]["allowed"] is True
    assert report["estimated_pages"] >= 1
    assert report["static_extraction_viable"] is True
    assert report["recommended_command"].startswith("tocmancer docs")
    assert report["sitemap_available"] is False


def test_doctor_url_is_bounded(monkeypatch: object) -> None:
    _patch(monkeypatch)
    doctor_url("https://example.test/docs/index.html", timeout=5)
    # Bounded preflight: only the start page and sitemap.xml are fetched.
    assert len(DoctorFetcher.calls) <= 2


def test_doctor_url_handles_unreachable_start(monkeypatch: object, tmp_path: Path) -> None:
    class DeadFetcher(DoctorFetcher):
        def fetch(self, url: str, **_: object) -> FetchResponse:
            return FetchResponse(
                url=url,
                text="",
                record=FetchRecord(url=url, status_code=503, final_url=url),
                headers={},
            )

    DoctorFetcher.calls = []
    monkeypatch.setattr(app_module, "Fetcher", DeadFetcher)
    monkeypatch.setattr(
        app_module,
        "load_robots_policy",
        lambda url, *, timeout: parse_robots_policy("", robots_url=f"{url}/robots.txt"),
    )
    report = doctor_url("https://example.test/docs/index.html", timeout=5)
    assert report["static_extraction_viable"] is False
    assert report["recommended_command"] is None
