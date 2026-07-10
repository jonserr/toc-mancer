"""Docusaurus documentation adapter."""

from __future__ import annotations

from tocmancer.web.adapters.base import DocumentationAdapter

DOCUSAURUS = DocumentationAdapter(
    name="docusaurus",
    marker_selectors=[
        ".theme-doc-sidebar-container",
        ".theme-doc-markdown",
        "script[src*='docusaurus']",
        "html[data-theme]",
    ],
    toc_selectors=[".theme-doc-sidebar-container a", "nav.menu a", ".table-of-contents a"],
    content_selectors=[
        "article .theme-doc-markdown",
        ".theme-doc-markdown",
        "main article",
        "main",
    ],
)
