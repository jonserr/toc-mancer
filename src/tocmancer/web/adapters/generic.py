"""Generic static documentation adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

GENERIC = DocumentationAdapter(
    name="generic",
    toc_selectors=[
        "nav[aria-label='Documentation'] a",
        "nav[aria-label='Table of contents'] a",
        ".sidebar a",
        ".toc a",
        ".toctree-wrapper a",
        "aside a",
    ],
    content_selectors=["main", "article", "[role='main']", ".content", "#content", ".document"],
)
