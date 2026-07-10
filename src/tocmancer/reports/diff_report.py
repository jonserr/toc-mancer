"""Documentation-change reports built from two manifests."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

SIGNIFICANT_CONFIDENCE_DELTA = 0.05


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _headings(source: dict[str, Any]) -> list[str]:
    headings = source.get("headings")
    if isinstance(headings, list):
        return [str(item) for item in headings]
    return []


def _page_change(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any] | None:
    """Describe how one page changed between manifests, or None if unchanged."""
    change: dict[str, Any] = {}
    if old.get("content_hash") != new.get("content_hash"):
        change["content_hash"] = {
            "old": old.get("content_hash"),
            "new": new.get("content_hash"),
        }
    old_headings, new_headings = _headings(old), _headings(new)
    if old_headings != new_headings and (old_headings or new_headings):
        change["headings"] = {
            "added": [h for h in new_headings if h not in old_headings],
            "removed": [h for h in old_headings if h not in new_headings],
        }
    if old.get("code_blocks") != new.get("code_blocks"):
        change["code_blocks"] = {"old": old.get("code_blocks"), "new": new.get("code_blocks")}
    return change or None


def diff_manifests(old_path: Path, new_path: Path) -> dict[str, Any]:
    old = load_manifest(old_path)
    new = load_manifest(new_path)
    old_sources = {item.get("source"): item for item in old.get("sources", [])}
    new_sources = {item.get("source"): item for item in new.get("sources", [])}

    added = sorted(source for source in new_sources if source not in old_sources)
    removed = sorted(source for source in old_sources if source not in new_sources)
    shared = sorted(old_sources.keys() & new_sources.keys())

    changed: dict[str, dict[str, Any]] = {}
    unchanged: list[str] = []
    for source in shared:
        change = _page_change(old_sources[source], new_sources[source])
        if change:
            changed[source] = change
        else:
            unchanged.append(source)

    old_confidence = old.get("confidence")
    new_confidence = new.get("confidence")
    confidence_delta = None
    if isinstance(old_confidence, int | float) and isinstance(new_confidence, int | float):
        confidence_delta = round(new_confidence - old_confidence, 3)

    return {
        "old": str(old_path),
        "new": str(new_path),
        "old_status": old.get("status"),
        "new_status": new.get("status"),
        "status_changed": old.get("status") != new.get("status"),
        "old_confidence": old_confidence,
        "new_confidence": new_confidence,
        "confidence_delta": confidence_delta,
        "confidence_changed_significantly": (
            confidence_delta is not None and abs(confidence_delta) >= SIGNIFICANT_CONFIDENCE_DELTA
        ),
        "added_sources": added,
        "removed_sources": removed,
        "changed_sources": sorted(changed),
        "unchanged_sources": unchanged,
        "changes": changed,
        "artifact_count_delta": len(new.get("artifacts", [])) - len(old.get("artifacts", [])),
    }


def render_diff_text(diff: dict[str, Any]) -> str:
    lines = [
        f"Old: {diff['old']} (status={diff['old_status']}, confidence={diff['old_confidence']})",
        f"New: {diff['new']} (status={diff['new_status']}, confidence={diff['new_confidence']})",
        f"Status changed: {diff['status_changed']}",
        f"Confidence delta: {diff['confidence_delta']}"
        + (" (significant)" if diff["confidence_changed_significantly"] else ""),
        "",
        f"Added pages ({len(diff['added_sources'])}):",
        *[f"  + {source}" for source in diff["added_sources"]],
        f"Removed pages ({len(diff['removed_sources'])}):",
        *[f"  - {source}" for source in diff["removed_sources"]],
        f"Changed pages ({len(diff['changed_sources'])}):",
    ]
    for source in diff["changed_sources"]:
        change = diff["changes"][source]
        details = []
        if "content_hash" in change:
            details.append("content")
        if "headings" in change:
            headings = change["headings"]
            details.append(f"headings (+{len(headings['added'])}/-{len(headings['removed'])})")
        if "code_blocks" in change:
            details.append(
                f"code blocks {change['code_blocks']['old']} -> {change['code_blocks']['new']}"
            )
        lines.append(f"  ~ {source} [{', '.join(details)}]")
    lines.append(f"Unchanged pages: {len(diff['unchanged_sources'])}")
    return "\n".join(lines)


def render_diff_html(diff: dict[str, Any]) -> str:
    def _list(items: list[str], css: str) -> str:
        if not items:
            return "<p class='empty'>none</p>"
        rows = "".join(f"<li class='{css}'>{escape(item)}</li>" for item in items)
        return f"<ul>{rows}</ul>"

    changed_rows = []
    for source in diff["changed_sources"]:
        change = diff["changes"][source]
        parts = []
        if "content_hash" in change:
            parts.append("content changed")
        if "headings" in change:
            added = ", ".join(escape(h) for h in change["headings"]["added"]) or "-"
            removed = ", ".join(escape(h) for h in change["headings"]["removed"]) or "-"
            parts.append(f"headings added: {added}; removed: {removed}")
        if "code_blocks" in change:
            parts.append(
                f"code blocks {change['code_blocks']['old']} &rarr; {change['code_blocks']['new']}"
            )
        changed_rows.append(
            f"<li class='changed'><strong>{escape(source)}</strong><br>{'; '.join(parts)}</li>"
        )
    changed_html = (
        f"<ul>{''.join(changed_rows)}</ul>" if changed_rows else "<p class='empty'>none</p>"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>tocmancer diff report</title>
  <style>
    body {{ max-width: 90ch; margin: 2rem auto; padding: 0 1rem; font-family: system-ui, sans-serif; line-height: 1.5; }}
    .added {{ color: #116329; }}
    .removed {{ color: #a40e26; }}
    .changed {{ color: #953800; }}
    .empty {{ color: #667; }}
    code {{ background: #f6f8fa; padding: 0.1rem 0.3rem; border-radius: 4px; }}
    table {{ border-collapse: collapse; }}
    td, th {{ border: 1px solid #d8dee4; padding: 0.3rem 0.6rem; text-align: left; }}
  </style>
</head>
<body>
<h1>Documentation diff report</h1>
<table>
  <tr><th></th><th>Manifest</th><th>Status</th><th>Confidence</th></tr>
  <tr><td>Old</td><td><code>{escape(diff["old"])}</code></td><td>{escape(str(diff["old_status"]))}</td><td>{diff["old_confidence"]}</td></tr>
  <tr><td>New</td><td><code>{escape(diff["new"])}</code></td><td>{escape(str(diff["new_status"]))}</td><td>{diff["new_confidence"]}</td></tr>
</table>
<p>Confidence delta: <strong>{diff["confidence_delta"]}</strong>
{"(significant)" if diff["confidence_changed_significantly"] else ""}</p>
<h2>Added pages ({len(diff["added_sources"])})</h2>
{_list(diff["added_sources"], "added")}
<h2>Removed pages ({len(diff["removed_sources"])})</h2>
{_list(diff["removed_sources"], "removed")}
<h2>Changed pages ({len(diff["changed_sources"])})</h2>
{changed_html}
<h2>Unchanged pages ({len(diff["unchanged_sources"])})</h2>
<p>{len(diff["unchanged_sources"])} pages unchanged.</p>
</body>
</html>
"""
