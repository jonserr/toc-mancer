"""Sphinx documentation adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

SPHINX = DocumentationAdapter(
    name="sphinx",
    marker_selectors=[
        "div.document",
        ".sphinxsidebar",
        ".toctree-wrapper",
        "meta[name='generator'][content*='Sphinx']",
    ],
    toc_selectors=[
        ".sphinxsidebarwrapper a",
        ".toctree-wrapper a",
        "div.sphinxsidebar a",
        "nav[aria-label='Main'] a",
    ],
    content_selectors=["div.body", "main", "article", "[role='main']"],
)
