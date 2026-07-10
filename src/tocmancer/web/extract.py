"""Static HTML content extraction, structure preservation, and JS detection."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag
from markdownify import markdownify as md

from tocmancer.config import TocMancerConfig
from tocmancer.core.hashes import sha256_text
from tocmancer.core.models import ExtractedPage
from tocmancer.core.sections import split_sections
from tocmancer.web.adapters import select_adapter
from tocmancer.web.url_rules import resolve_url, same_host

COMMON_CONTENT_SELECTORS = ["main", "article", "[role='main']", ".content", "#content", ".document"]

LANGUAGE_CLASS_RE = re.compile(r"(?:language|lang|highlight)-([\w+#-]+)")
NON_LANGUAGE_HINTS = {"default", "text", "none", "output"}


@dataclass(slots=True)
class JsRenderEvidence:
    required: bool
    evidence: list[str] = field(default_factory=list)


def detect_js_render_required(html: str, extracted_text: str = "") -> JsRenderEvidence:
    soup = BeautifulSoup(html, "lxml")
    visible_text = soup.get_text(" ", strip=True)
    script_chars = sum(
        len(script.get_text(" ", strip=True)) + len(script.get("src", ""))
        for script in soup.find_all("script")
    )
    html_chars = max(len(html), 1)
    text_ratio = len(visible_text) / html_chars
    evidence: list[str] = []
    if len(extracted_text.strip()) < 120:
        evidence.append("low extracted main-content character count")
    if len(soup.select("nav a, aside a, .sidebar a, .theme-doc-sidebar-container a")) == 0:
        evidence.append("sidebar links absent from static HTML")
    if script_chars / html_chars > 0.18 and text_ratio < 0.08:
        evidence.append("script-heavy HTML with low text ratio")
    if (
        re.search(r"__NEXT_DATA__|window\.__NUXT__|id=\"root\"|id=\"__docusaurus\"", html)
        and len(visible_text) < 400
    ):
        evidence.append("client-side framework marker with sparse static text")
    return JsRenderEvidence(required=len(evidence) >= 2, evidence=evidence)


def extract_page(
    url: str, html: str, *, config: TocMancerConfig | None = None, no_images: bool = False
) -> ExtractedPage:
    config = config or TocMancerConfig()
    soup = BeautifulSoup(html, "lxml")
    adapter = select_adapter(soup, url=url, config=config)
    selectors = [*config.selectors.content, *adapter.content_selectors, *COMMON_CONTENT_SELECTORS]
    content = _first_content(soup, selectors) or soup.body or soup
    content_soup = BeautifulSoup(str(content), "lxml")
    for tag in content_soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()
    if no_images:
        for image in content_soup.find_all("img"):
            image.decompose()
    _normalize_admonitions(content_soup)
    _normalize_api_signatures(content_soup)
    title = _title(soup, content_soup, url)
    body = content_soup.body or content_soup
    content_html = "".join(str(child) for child in body.children).strip() or str(body)
    text = body.get_text("\n", strip=True)
    headings = [
        heading.get_text(" ", strip=True)
        for heading in body.find_all(["h1", "h2", "h3"])
        if heading.get_text(strip=True)
    ]
    code_blocks = len(body.find_all(["pre", "code"]))
    markdown = md(
        content_html,
        heading_style="ATX",
        code_language_callback=_code_language,
    ).strip()
    internal_links = _internal_links(body, url)
    nav_text = " ".join(
        tag.get_text(" ", strip=True) for tag in soup.select("nav, footer, header, aside")
    )
    contamination = 0.0 if not text else min(len(nav_text) / max(len(text), 1), 1.0)
    return ExtractedPage(
        url=url,
        title=title,
        text=text,
        html=content_html,
        markdown=markdown,
        headings=headings,
        code_blocks=code_blocks,
        content_hash=sha256_text(text),
        sections=split_sections(content_html, page_title=title),
        internal_links=internal_links,
        metadata={
            "adapter": adapter.name,
            "nav_footer_contamination_ratio": round(contamination, 3),
            "js_render_evidence": detect_js_render_required(html, text).evidence,
        },
    )


def _code_language(pre_tag: Tag) -> str:
    """Recover the code language from common documentation-framework markup."""
    candidates: list[str] = []
    for element in (pre_tag, pre_tag.find("code"), pre_tag.parent):
        if element is None or not isinstance(element, Tag):
            continue
        candidates.extend(element.get("class") or [])
        data_language = element.get("data-language")
        if data_language:
            return str(data_language)
    for class_name in candidates:
        match = LANGUAGE_CLASS_RE.match(class_name)
        if match and match.group(1).lower() not in NON_LANGUAGE_HINTS:
            return match.group(1)
    return ""


def _normalize_admonitions(soup: BeautifulSoup) -> None:
    """Turn Sphinx/MkDocs/Docusaurus admonitions into blockquotes with a bold label."""
    selector = "div.admonition, div[class*='theme-admonition'], aside.admonition"
    for tag in soup.select(selector):
        title_el = tag.select_one(".admonition-title")
        label = title_el.get_text(" ", strip=True) if title_el else "Note"
        if title_el:
            title_el.decompose()
        blockquote = soup.new_tag("blockquote")
        strong_p = soup.new_tag("p")
        strong = soup.new_tag("strong")
        strong.string = f"{label}:"
        strong_p.append(strong)
        blockquote.append(strong_p)
        for child in list(tag.children):
            blockquote.append(child.extract())
        tag.replace_with(blockquote)


def _normalize_api_signatures(soup: BeautifulSoup) -> None:
    """Render Sphinx API signatures (<dt class='sig'>) as code so they survive conversion."""
    for dt in soup.select("dt.sig"):
        signature = dt.get_text(" ", strip=True).replace("\xb6", "").strip()
        if not signature:
            continue
        pre = soup.new_tag("pre")
        code = soup.new_tag("code")
        code.string = signature
        pre.append(code)
        dt.replace_with(pre)


def _internal_links(body: Tag, page_url: str) -> list[str]:
    """Absolute same-host link targets referenced by this page's content."""
    links: list[str] = []
    for anchor in body.find_all("a"):
        href = anchor.get("href")
        if not href or href.startswith("#"):
            continue
        resolved = resolve_url(page_url, href)
        if resolved and same_host(resolved, page_url):
            links.append(resolved)
    return list(dict.fromkeys(links))


def _first_content(soup: BeautifulSoup, selectors: list[str]) -> Tag | None:
    for selector in selectors:
        if not selector:
            continue
        match = soup.select_one(selector)
        if match and match.get_text(strip=True):
            return match
    return None


def _title(soup: BeautifulSoup, content_soup: BeautifulSoup, url: str) -> str:
    for selector in ["h1", "title"]:
        tag = content_soup.find(selector) or soup.find(selector)
        if tag and tag.get_text(strip=True):
            return tag.get_text(" ", strip=True)
    return url.rstrip("/").rsplit("/", 1)[-1] or url
