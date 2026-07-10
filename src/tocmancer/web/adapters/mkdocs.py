"""MkDocs documentation adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

MKDOCS = DocumentationAdapter(
    name="mkdocs",
    marker_selectors=[".md-sidebar", ".md-content", "meta[name='generator'][content*='MkDocs']"],
    toc_selectors=[".md-nav a", ".md-sidebar a", "nav.md-nav a"],
    content_selectors=["article.md-content__inner", ".md-content", "main", "article"],
)
