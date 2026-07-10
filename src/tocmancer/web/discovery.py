"""Static documentation URL discovery."""

from __future__ import annotations

from collections.abc import Callable

from bs4 import BeautifulSoup

from tocmancer.config import TocMancerConfig
from tocmancer.core.models import DiscoveryResult, SkippedItem
from tocmancer.web.adapters import select_adapter
from tocmancer.web.sitemap import parse_sitemap
from tocmancer.web.url_rules import in_default_scope, normalize_url, resolve_url

COMMON_TOC_SELECTORS = [
    "nav[aria-label='Documentation'] a",
    "nav[aria-label='Table of contents'] a",
    "nav[aria-label='Main'] a",
    ".sidebar a",
    ".toc a",
    ".toctree-wrapper a",
    "aside a",
]


def discover_urls(
    start_url: str,
    html: str,
    *,
    config: TocMancerConfig,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    max_pages: int,
    sitemap_xml: str | None = None,
    sitemap_loader: Callable[[str], str | None] | None = None,
) -> DiscoveryResult:
    soup = BeautifulSoup(html, "lxml")
    adapter = select_adapter(soup, url=start_url, config=config)
    merged_include = [*config.site.include, *(include or [])]
    merged_exclude = [*config.site.exclude, *(exclude or [])]
    skipped: list[SkippedItem] = []

    strategies: list[tuple[str, list[str]]] = [
        (f"adapter:{adapter.name}", adapter.toc_selectors),
        ("config:selectors", config.selectors.toc),
        ("common:toc", COMMON_TOC_SELECTORS),
    ]
    for method, selectors in strategies:
        urls, duplicates, method_skips = _links_from_selectors(
            soup,
            start_url,
            selectors,
            include=merged_include,
            exclude=merged_exclude,
            max_pages=max_pages,
        )
        skipped.extend(method_skips)
        if len(urls) > 1:
            return DiscoveryResult(
                urls=urls,
                method=method,
                duplicate_count=duplicates,
                skipped=skipped,
                toc_confidence=1.0 if method.startswith("adapter") else 0.8,
            )

    sitemap = sitemap_xml
    if sitemap is None and sitemap_loader is not None:
        sitemap = sitemap_loader(start_url)
    if sitemap:
        sitemap_urls = [
            url
            for url in parse_sitemap(sitemap)
            if in_default_scope(url, start_url, include=merged_include, exclude=merged_exclude)
        ]
        if sitemap_urls:
            urls = _dedupe([normalize_url(start_url), *sitemap_urls])[:max_pages]
            return DiscoveryResult(
                urls=urls,
                method="sitemap",
                skipped=skipped,
                toc_confidence=0.55,
                sitemap_used=True,
            )

    urls, duplicates, method_skips = _links_from_selectors(
        soup,
        start_url,
        ["a[href]"],
        include=merged_include,
        exclude=merged_exclude,
        max_pages=max_pages,
    )
    skipped.extend(method_skips)
    return DiscoveryResult(
        urls=urls or [normalize_url(start_url)],
        method="fallback:shallow",
        duplicate_count=duplicates,
        skipped=skipped,
        toc_confidence=0.35 if len(urls) > 1 else 0.15,
    )


def _links_from_selectors(
    soup: BeautifulSoup,
    start_url: str,
    selectors: list[str],
    *,
    include: list[str],
    exclude: list[str],
    max_pages: int,
) -> tuple[list[str], int, list[SkippedItem]]:
    candidates = [normalize_url(start_url)]
    skipped: list[SkippedItem] = []
    seen_raw = 0
    for selector in selectors:
        for link in soup.select(selector):
            href = link.get("href")
            resolved = resolve_url(start_url, href) if href else None
            if resolved is None:
                continue
            seen_raw += 1
            if in_default_scope(resolved, start_url, include=include, exclude=exclude):
                candidates.append(resolved)
            else:
                skipped.append(SkippedItem(source=resolved, reason="outside crawl scope"))
    deduped = _dedupe(candidates)
    duplicate_count = max(seen_raw + 1 - len(deduped), 0)
    return deduped[:max_pages], duplicate_count, skipped


def _dedupe(urls: list[str]) -> list[str]:
    return list(dict.fromkeys(normalize_url(url) for url in urls))
