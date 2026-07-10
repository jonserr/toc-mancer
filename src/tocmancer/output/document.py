"""Utilities for combining document parts and extracted pages."""

from __future__ import annotations

from html import escape

from tocmancer.core.models import DocumentPart, ExtractedPage
from tocmancer.output.links import (
    LinkRewriteReport,
    page_anchor_map,
    rewrite_html_links,
    rewrite_markdown_links,
)


def parts_to_markdown(parts: list[DocumentPart], title: str) -> str:
    lines = [f"# {title}", ""]
    for part in parts:
        heading = part.section or part.title or part.source
        lines.extend([f"## {heading}", "", f"_Source: {part.source}_", "", part.text.strip(), ""])
    return "\n".join(lines).strip() + "\n"


def pages_to_markdown(pages: list[ExtractedPage], title: str) -> str:
    lines = [f"# {title}", ""]
    for page in pages:
        lines.extend(
            [f"## {page.title}", "", f"_Source: {page.url}_", "", page.markdown.strip(), ""]
        )
    return "\n".join(lines).strip() + "\n"


def consolidated_markdown(pages: list[ExtractedPage], title: str) -> tuple[str, LinkRewriteReport]:
    """Markdown with per-page anchors and internal links rewritten to them."""
    anchor_map = page_anchor_map(pages)
    anchors = list(anchor_map.values())
    report = LinkRewriteReport()
    lines = [f"# {title}", ""]
    for page, anchor in zip(pages, anchors, strict=True):
        body = rewrite_markdown_links(page.markdown.strip(), page.url, anchor_map, report)
        lines.extend(
            [
                f'<a id="{anchor}"></a>',
                "",
                f"## {page.title}",
                "",
                f"_Source: {page.url}_",
                "",
                body,
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n", report


def consolidated_html(pages: list[ExtractedPage], title: str) -> tuple[str, LinkRewriteReport]:
    """HTML with per-page anchors and internal links rewritten to them."""
    anchor_map = page_anchor_map(pages)
    anchors = list(anchor_map.values())
    report = LinkRewriteReport()
    body = [f"<h1>{escape(title)}</h1>"]
    for page, anchor in zip(pages, anchors, strict=True):
        content = rewrite_html_links(page.html, page.url, anchor_map, report)
        body.append(f'<article id="{escape(anchor)}" data-source="{escape(page.url)}">')
        body.append(f"<h2>{escape(page.title)}</h2><p><em>Source: {escape(page.url)}</em></p>")
        body.append(content)
        body.append("</article>")
    return html_shell(title, "\n".join(body)), report


def parts_to_text(parts: list[DocumentPart], title: str) -> str:
    chunks = [title, "=" * len(title), ""]
    for part in parts:
        heading = part.section or part.title or part.source
        chunks.extend(
            [heading, "-" * len(heading), f"Source: {part.source}", "", part.text.strip(), ""]
        )
    return "\n".join(chunks).strip() + "\n"


def pages_to_text(pages: list[ExtractedPage], title: str) -> str:
    chunks = [title, "=" * len(title), ""]
    for page in pages:
        chunks.extend(
            [page.title, "-" * len(page.title), f"Source: {page.url}", "", page.text.strip(), ""]
        )
    return "\n".join(chunks).strip() + "\n"


def parts_to_html(parts: list[DocumentPart], title: str) -> str:
    body = [f"<h1>{escape(title)}</h1>"]
    for part in parts:
        heading = part.section or part.title or part.source
        body.append(
            f"<article><h2>{escape(heading)}</h2><p><em>Source: {escape(part.source)}</em></p>"
        )
        body.append(f"<pre>{escape(part.text.strip())}</pre></article>")
    return html_shell(title, "\n".join(body))


def pages_to_html(pages: list[ExtractedPage], title: str) -> str:
    body = [f"<h1>{escape(title)}</h1>"]
    for page in pages:
        body.append(f'<article data-source="{escape(page.url)}">')
        body.append(f"<h2>{escape(page.title)}</h2><p><em>Source: {escape(page.url)}</em></p>")
        body.append(page.html)
        body.append("</article>")
    return html_shell(title, "\n".join(body))


def html_shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <style>
    body {{ max-width: 78ch; margin: 3rem auto; padding: 0 1rem; font-family: system-ui, sans-serif; line-height: 1.55; }}
    pre, code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    pre {{ overflow-x: auto; background: #f6f8fa; padding: 1rem; border-radius: 6px; }}
    article {{ margin: 2.5rem 0; border-top: 1px solid #d8dee4; padding-top: 1.5rem; }}
    img {{ max-width: 100%; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""
