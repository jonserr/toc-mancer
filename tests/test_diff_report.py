"""Documentation diff reports from synthetic manifests (text/json/html)."""

import json
from pathlib import Path

from tocmancer.reports.diff_report import (
    diff_manifests,
    render_diff_html,
    render_diff_text,
)

OLD = {
    "status": "success",
    "confidence": 0.9,
    "artifacts": [{"path": "docs.md"}],
    "sources": [
        {"source": "https://x/a", "content_hash": "h1", "headings": ["Intro"], "code_blocks": 1},
        {"source": "https://x/b", "content_hash": "hb", "headings": ["B"], "code_blocks": 0},
    ],
}

NEW = {
    "status": "success",
    "confidence": 0.7,
    "artifacts": [{"path": "docs.md"}],
    "sources": [
        {
            "source": "https://x/a",
            "content_hash": "h2",
            "headings": ["Intro", "Details"],
            "code_blocks": 2,
        },
        {"source": "https://x/c", "content_hash": "hc", "headings": ["C"], "code_blocks": 0},
    ],
}


def _write(tmp_path: Path):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    old.write_text(json.dumps(OLD), encoding="utf-8")
    new.write_text(json.dumps(NEW), encoding="utf-8")
    return old, new


def test_diff_classifies_pages(tmp_path: Path) -> None:
    old, new = _write(tmp_path)
    diff = diff_manifests(old, new)
    assert diff["added_sources"] == ["https://x/c"]
    assert diff["removed_sources"] == ["https://x/b"]
    assert diff["changed_sources"] == ["https://x/a"]
    assert diff["unchanged_sources"] == []
    assert diff["confidence_delta"] == -0.2
    assert diff["confidence_changed_significantly"]
    assert diff["status_changed"] is False


def test_diff_records_heading_and_code_changes(tmp_path: Path) -> None:
    old, new = _write(tmp_path)
    diff = diff_manifests(old, new)
    change = diff["changes"]["https://x/a"]
    assert change["headings"]["added"] == ["Details"]
    assert change["code_blocks"] == {"old": 1, "new": 2}


def test_render_text_and_html(tmp_path: Path) -> None:
    old, new = _write(tmp_path)
    diff = diff_manifests(old, new)
    text = render_diff_text(diff)
    assert "+ https://x/c" in text
    assert "- https://x/b" in text
    assert "~ https://x/a" in text
    html = render_diff_html(diff)
    assert "<html" in html
    assert "Documentation diff report" in html
