"""Read the Docs theme adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

READTHEDOCS = DocumentationAdapter(
    name="readthedocs",
    marker_selectors=[".wy-nav-side", ".wy-nav-content", ".rst-content"],
    toc_selectors=[".wy-menu-vertical a", ".toctree-wrapper a"],
    content_selectors=[".rst-content", ".wy-nav-content", "main", "article"],
    url_patterns=["readthedocs.io", "rtfd.io"],
)
