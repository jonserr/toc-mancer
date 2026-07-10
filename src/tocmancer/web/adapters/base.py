"""Adapter interface for documentation frameworks.

An adapter bundles the knowledge needed to compile one family of
documentation sites: how to *detect* the framework, how to *discover* the
pages of a section, how to *extract* readable content, and how to *score*
extraction confidence. The built-in adapters are declarative (selector
lists) and share one engine via the default method implementations; an
adapter subclass may override any stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from bs4 import BeautifulSoup

if TYPE_CHECKING:
    from tocmancer.config import TocMancerConfig
    from tocmancer.core.models import (
        DiscoveryResult,
        ExtractedPage,
        FetchRecord,
        QualityResult,
    )


@dataclass(slots=True)
class AdapterDetectionResult:
    adapter: str
    score: float
    evidence: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DocumentationAdapter:
    name: str
    marker_selectors: list[str] = field(default_factory=list)
    toc_selectors: list[str] = field(default_factory=list)
    content_selectors: list[str] = field(default_factory=list)
    url_patterns: list[str] = field(default_factory=list)

    # -- detection ---------------------------------------------------------
    def detect(self, soup: BeautifulSoup, url: str = "") -> AdapterDetectionResult:
        evidence: list[str] = []
        matched = 0
        for selector in self.marker_selectors:
            if soup.select_one(selector):
                matched += 1
                evidence.append(f"selector:{selector}")
        score = matched / len(self.marker_selectors) if self.marker_selectors else 0.0
        for pattern in self.url_patterns:
            if pattern in url:
                score = min(1.0, score + 0.5)
                evidence.append(f"url:{pattern}")
        return AdapterDetectionResult(adapter=self.name, score=round(score, 3), evidence=evidence)

    def matches(self, soup: BeautifulSoup) -> bool:
        return any(soup.select_one(selector) for selector in self.marker_selectors)

    def match_score(self, soup: BeautifulSoup, url: str = "") -> float:
        return self.detect(soup, url).score

    # -- crawl stages (default implementations share one engine) -----------
    def discover_pages(
        self,
        start_url: str,
        soup_or_html: BeautifulSoup | str,
        *,
        config: TocMancerConfig,
        include: list[str] | None = None,
        exclude: list[str] | None = None,
        max_pages: int,
        sitemap_loader: Any = None,
    ) -> DiscoveryResult:
        from tocmancer.web.discovery import discover_urls

        html = str(soup_or_html)
        return discover_urls(
            start_url,
            html,
            config=config,
            include=include,
            exclude=exclude,
            max_pages=max_pages,
            sitemap_loader=sitemap_loader,
        )

    def extract_content(
        self,
        url: str,
        html: str,
        *,
        config: TocMancerConfig | None = None,
        no_images: bool = False,
    ) -> ExtractedPage:
        from tocmancer.web.extract import extract_page

        return extract_page(url, html, config=config, no_images=no_images)

    def score_confidence(
        self,
        pages: list[ExtractedPage],
        *,
        discovery: DiscoveryResult,
        fetch_records: list[FetchRecord],
    ) -> QualityResult:
        from tocmancer.web.quality import score_hosted_docs

        return score_hosted_docs(pages, discovery=discovery, fetch_records=fetch_records)
