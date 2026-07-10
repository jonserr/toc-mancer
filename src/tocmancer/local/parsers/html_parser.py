"""Parser for lightweight HTML/XML files."""

from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_html_file(path: Path, root: Path) -> list[DocumentPart]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    title_tag = soup.find(["h1", "title"])
    title = (
        title_tag.get_text(" ", strip=True) if title_tag else path.stem.replace("-", " ").title()
    )
    text = soup.get_text("\n", strip=True)
    return [
        DocumentPart(
            source=relative_posix(path, root),
            type="html" if path.suffix.lower() != ".xml" else "xml",
            title=title,
            section=title,
            text=text,
        )
    ]
