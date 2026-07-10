"""Structured event logging: JSON line shape and crawl integration."""

import io
import json
from pathlib import Path

import tocmancer.app as app_module
from tocmancer.app import run_docs
from tocmancer.core.events import EventLogger
from tocmancer.core.models import FetchRecord
from tocmancer.web.fetcher import FetchResponse

PROSE = "Static documentation text with plenty of extractable words. " * 20
INDEX_HTML = f"""
<!doctype html>
<html><body>
  <div class="sidebar"><a href="guide.html">Guide</a></div>
  <main><h1>Index</h1><p>{PROSE}</p></main>
</body></html>
"""
PAGE_HTML = f"<!doctype html><html><body><main><h1>Guide</h1><p>{PROSE}</p></main></body></html>"


class Fetcher:
    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def __enter__(self) -> "Fetcher":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def fetch(self, url: str, **_: object) -> FetchResponse:
        text = INDEX_HTML if url.endswith("index.html") else PAGE_HTML
        return FetchResponse(
            url=url,
            text=text,
            record=FetchRecord(url=url, status_code=200, final_url=url),
            headers={},
        )


def test_json_event_shape() -> None:
    stream = io.StringIO()
    logger = EventLogger(log_format="json", stream=stream)
    logger.emit("page_fetched", url="https://x/a", status=200)
    record = json.loads(stream.getvalue().strip())
    assert record["event"] == "page_fetched"
    assert record["url"] == "https://x/a"
    assert record["status"] == 200
    assert "timestamp" in record


def test_text_mode_is_silent() -> None:
    stream = io.StringIO()
    EventLogger(log_format="text", stream=stream).emit("crawl_started", url="x")
    assert stream.getvalue() == ""


def test_run_docs_json_logs(monkeypatch: object, tmp_path: Path, capsys) -> None:
    monkeypatch.setattr(app_module, "Fetcher", Fetcher)
    run_docs(
        "https://example.test/docs/index.html",
        output_format="md",
        out_dir=tmp_path,
        name="events",
        max_pages=10,
        delay=0,
        timeout=5,
        ignore_robots=True,
        all_pages=True,
        log_format="json",
    )
    lines = [line for line in capsys.readouterr().err.splitlines() if line.strip().startswith("{")]
    events = [json.loads(line)["event"] for line in lines]
    assert "crawl_started" in events
    assert "output_written" in events
    assert "crawl_finished" in events
