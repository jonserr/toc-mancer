"""Inspection report helpers."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from tocmancer.config import TocMancerConfig
from tocmancer.web.adapters import select_adapter
from tocmancer.web.discovery import discover_urls
from tocmancer.web.extract import detect_js_render_required


def build_inspect_report(
    url: str,
    html: str,
    *,
    config: TocMancerConfig,
    max_pages: int,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    adapter = select_adapter(soup, url=url, config=config)
    discovery = discover_urls(
        url,
        html,
        config=config,
        include=include,
        exclude=exclude,
        max_pages=max_pages,
    )
    js_evidence = detect_js_render_required(html)
    return {
        "url": url,
        "adapter": adapter.name,
        "discovery_method": discovery.method,
        "discovered_pages": len(discovery.urls),
        "sample_urls": discovery.urls[:10],
        "toc_confidence": discovery.toc_confidence,
        "js_render_required": js_evidence.required,
        "js_render_evidence": js_evidence.evidence,
        "skipped": [
            {"source": item.source, "reason": item.reason} for item in discovery.skipped[:20]
        ],
    }
