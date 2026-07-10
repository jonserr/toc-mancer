"""Internal-link rewriting for consolidated artifacts.

Links between compiled pages become local anchors (``#install``) so the
consolidated document is navigable offline. External links are untouched.
Internal links whose target page was not compiled are counted as broken and
rewritten to their absolute source URL so they remain usable online.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from tocmancer.core.anchors import AnchorRegistry
from tocmancer.core.models import ExtractedPage
from tocmancer.web.url_rules import normalize_url, resolve_url, same_host

MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(\s+\"[^\"]*\")?\)")


@dataclass(slots=True)
class LinkRewriteReport:
    rewritten: int = 0
    external: int = 0
    fragment_only: int = 0
    broken: list[str] = field(default_factory=list)

    @property
    def broken_count(self) -> int:
        return len(self.broken)

    def to_record(self) -> dict[str, object]:
        return {
            "internal_links_rewritten": self.rewritten,
            "external_links_kept": self.external,
            "fragment_links_kept": self.fragment_only,
            "broken_internal_links": sorted(set(self.broken)),
            "broken_internal_link_count": len(set(self.broken)),
        }


def page_anchor_map(pages: list[ExtractedPage]) -> dict[str, str]:
    """Deterministic page-URL -> anchor map in document (write) order."""
    registry = AnchorRegistry()
    return {normalize_url(page.url): registry.register(page.title) for page in pages}


def classify_target(href: str, page_url: str, anchor_map: dict[str, str]) -> tuple[str, str | None]:
    """Classify a link target: ('fragment'|'external'|'internal'|'broken', anchor|url)."""
    if not href or href.startswith("#"):
        return "fragment", None
    if href.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return "external", None
    fragmentless = href.split("#", 1)[0]
    if not fragmentless:
        return "fragment", None
    resolved = resolve_url(page_url, fragmentless)
    if resolved is None:
        return "external", None
    if not same_host(resolved, page_url):
        return "external", None
    normalized = normalize_url(resolved)
    anchor = anchor_map.get(normalized)
    if anchor is not None:
        return "internal", anchor
    return "broken", normalized


def rewrite_markdown_links(
    markdown: str,
    page_url: str,
    anchor_map: dict[str, str],
    report: LinkRewriteReport,
) -> str:
    def _replace(match: re.Match[str]) -> str:
        text, href, title = match.group(1), match.group(2), match.group(3) or ""
        kind, value = classify_target(href, page_url, anchor_map)
        if kind == "internal":
            report.rewritten += 1
            return f"[{text}](#{value})"
        if kind == "broken":
            report.broken.append(value or href)
            return f"[{text}]({value}{title})"
        if kind == "fragment":
            report.fragment_only += 1
        else:
            report.external += 1
        return match.group(0)

    return MARKDOWN_LINK_RE.sub(_replace, markdown)


def rewrite_html_links(
    html: str,
    page_url: str,
    anchor_map: dict[str, str],
    report: LinkRewriteReport,
) -> str:
    soup = BeautifulSoup(html, "lxml")
    for anchor_tag in soup.find_all("a"):
        href = anchor_tag.get("href")
        if href is None:
            continue
        kind, value = classify_target(href, page_url, anchor_map)
        if kind == "internal":
            anchor_tag["href"] = f"#{value}"
            report.rewritten += 1
        elif kind == "broken":
            anchor_tag["href"] = value or href
            report.broken.append(value or href)
        elif kind == "fragment":
            report.fragment_only += 1
        else:
            report.external += 1
    body = soup.body or soup
    return "".join(str(child) for child in body.children)
