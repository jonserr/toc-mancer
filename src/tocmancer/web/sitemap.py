"""Sitemap XML parsing."""

from __future__ import annotations

from bs4 import BeautifulSoup

from tocmancer.web.url_rules import normalize_url


def parse_sitemap(xml: str) -> list[str]:
    soup = BeautifulSoup(xml, "xml")
    urls: list[str] = []
    for loc in soup.find_all("loc"):
        text = loc.get_text(strip=True)
        if text:
            urls.append(normalize_url(text))
    return sorted(dict.fromkeys(urls))
