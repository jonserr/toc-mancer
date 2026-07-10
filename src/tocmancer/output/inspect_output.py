"""Analyze a consolidated output artifact (Markdown or HTML)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
MD_FENCE_RE = re.compile(r"^```", re.MULTILINE)
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MD_ANCHOR_RE = re.compile(r"<a id=\"([^\"]+)\"></a>")
MD_TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?[\s:|-]*-[-\s:|]*\|?\s*$", re.MULTILINE)


@dataclass(slots=True)
class OutputInspection:
    path: str
    format: str
    headings: int = 0
    duplicate_headings: int = 0
    code_blocks: int = 0
    tables: int = 0
    internal_links: int = 0
    external_links: int = 0
    broken_internal_links: int = 0
    broken_targets: list[str] = field(default_factory=list)
    empty_sections: int = 0
    boilerplate_estimate: str = "low"

    def to_record(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "format": self.format,
            "headings": self.headings,
            "duplicate_headings": self.duplicate_headings,
            "code_blocks": self.code_blocks,
            "tables": self.tables,
            "internal_links": self.internal_links,
            "external_links": self.external_links,
            "broken_internal_links": self.broken_internal_links,
            "broken_targets": self.broken_targets[:20],
            "empty_sections": self.empty_sections,
            "boilerplate_estimate": self.boilerplate_estimate,
        }


def inspect_output_file(path: Path) -> OutputInspection:
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix in {".md", ".markdown"}:
        return _inspect_markdown(path, text)
    if suffix in {".html", ".htm"}:
        return _inspect_html(path, text)
    raise ValueError(f"inspect-output supports .md and .html files, got: {path.name}")


def render_inspection(inspection: OutputInspection) -> str:
    lines = [
        f"Output: {inspection.path}",
        f"Format: {inspection.format}",
        f"Headings: {inspection.headings}",
        f"Duplicate headings: {inspection.duplicate_headings}",
        f"Code blocks: {inspection.code_blocks}",
        f"Tables: {inspection.tables}",
        f"Internal links rewritten: {inspection.internal_links}",
        f"Broken internal links: {inspection.broken_internal_links}",
        f"External links: {inspection.external_links}",
        f"Empty sections: {inspection.empty_sections}",
        f"Estimated nav/footer contamination: {inspection.boilerplate_estimate}",
    ]
    if inspection.broken_targets:
        lines.append("Broken targets (first 20):")
        lines.extend(f"- {target}" for target in inspection.broken_targets[:20])
    return "\n".join(lines)


def _boilerplate_estimate(lines: list[str]) -> str:
    meaningful = [line.strip() for line in lines if len(line.strip()) > 30]
    if not meaningful:
        return "low"
    counts = Counter(meaningful)
    repeated = sum(count for count in counts.values() if count >= 4)
    ratio = repeated / len(meaningful)
    if ratio > 0.15:
        return "high"
    if ratio > 0.05:
        return "medium"
    return "low"


def _inspect_markdown(path: Path, text: str) -> OutputInspection:
    inspection = OutputInspection(path=str(path), format="md")
    headings = [match.group(2).strip() for match in MD_HEADING_RE.finditer(text)]
    inspection.headings = len(headings)
    inspection.duplicate_headings = len(headings) - len(set(headings))
    inspection.code_blocks = len(MD_FENCE_RE.findall(text)) // 2
    inspection.tables = len(MD_TABLE_SEPARATOR_RE.findall(text))
    anchors = set(MD_ANCHOR_RE.findall(text))

    for match in MD_LINK_RE.finditer(text):
        target = match.group(1)
        if target.startswith("#"):
            inspection.internal_links += 1
            if target[1:] not in anchors:
                inspection.broken_internal_links += 1
                inspection.broken_targets.append(target)
        else:
            inspection.external_links += 1

    section_bodies = re.split(r"^##\s+", text, flags=re.MULTILINE)[1:]
    inspection.empty_sections = sum(
        1 for body in section_bodies if len(body.split("\n", 1)[-1].strip()) < 40
    )
    inspection.boilerplate_estimate = _boilerplate_estimate(text.splitlines())
    return inspection


def _inspect_html(path: Path, text: str) -> OutputInspection:
    inspection = OutputInspection(path=str(path), format="html")
    soup = BeautifulSoup(text, "lxml")
    headings = [tag.get_text(" ", strip=True) for tag in soup.find_all(["h1", "h2", "h3", "h4"])]
    inspection.headings = len(headings)
    inspection.duplicate_headings = len(headings) - len(set(headings))
    inspection.code_blocks = len(soup.find_all("pre"))
    inspection.tables = len(soup.find_all("table"))
    ids = {tag.get("id") for tag in soup.find_all(id=True)}

    for anchor in soup.find_all("a"):
        href = anchor.get("href") or ""
        if href.startswith("#"):
            inspection.internal_links += 1
            if href[1:] not in ids:
                inspection.broken_internal_links += 1
                inspection.broken_targets.append(href)
        elif href.startswith(("http://", "https://")):
            inspection.external_links += 1

    articles = soup.find_all("article")
    inspection.empty_sections = sum(
        1 for article in articles if len(article.get_text(strip=True)) < 80
    )
    inspection.boilerplate_estimate = _boilerplate_estimate(
        soup.get_text("\n", strip=True).splitlines()
    )
    return inspection
