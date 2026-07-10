"""PyData Sphinx documentation adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

PYDATA_SPHINX = DocumentationAdapter(
    name="pydata_sphinx",
    marker_selectors=[
        ".bd-sidebar",
        ".bd-article",
        ".bd-main",
        "meta[name='generator'][content*='Sphinx']",
    ],
    toc_selectors=[".bd-sidebar a", ".toctree-wrapper a", "nav.bd-links a"],
    content_selectors=["article.bd-article", ".bd-article", "main.bd-main", "main"],
)
