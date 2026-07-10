"""Split extracted page HTML into heading-delimited sections.

Sections are the unit for RAG chunking, search indexing, and output
inspection. Each section keeps its heading, heading level, section path
(the chain of ancestor headings), text, and the HTML it was built from.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup

HEADING_TAGS = ("h1", "h2", "h3", "h4")


@dataclass(slots=True)
class Section:
    heading: str
    level: int
    text: str
    html: str
    section_path: list[str] = field(default_factory=list)
    code_blocks: int = 0

    def to_record(self) -> dict[str, Any]:
        return {
            "heading": self.heading,
            "level": self.level,
            "section_path": self.section_path,
            "characters": len(self.text),
            "code_blocks": self.code_blocks,
        }


def split_sections(content_html: str, *, page_title: str) -> list[Section]:
    """Split content HTML at h1-h4 boundaries, tracking the heading hierarchy."""
    soup = BeautifulSoup(content_html, "lxml")
    body = soup.body or soup

    sections: list[Section] = []
    current_parts: list[str] = []
    current_heading = page_title
    current_level = 1
    path_stack: list[tuple[int, str]] = []

    def flush() -> None:
        html = "".join(current_parts).strip()
        if not html:
            return
        fragment = BeautifulSoup(html, "lxml")
        text = fragment.get_text("\n", strip=True)
        if not text:
            return
        sections.append(
            Section(
                heading=current_heading,
                level=current_level,
                text=text,
                html=html,
                section_path=[name for _, name in path_stack] or [current_heading],
                code_blocks=len(fragment.find_all("pre")),
            )
        )

    for element in body.children:
        name = getattr(element, "name", None)
        if name in HEADING_TAGS:
            flush()
            current_parts = []
            current_heading = element.get_text(" ", strip=True) or page_title
            current_level = int(name[1])
            while path_stack and path_stack[-1][0] >= current_level:
                path_stack.pop()
            path_stack.append((current_level, current_heading))
        current_parts.append(str(element))
    flush()

    if not sections:
        fragment = BeautifulSoup(content_html, "lxml")
        text = fragment.get_text("\n", strip=True)
        if text:
            sections.append(
                Section(
                    heading=page_title,
                    level=1,
                    text=text,
                    html=content_html,
                    section_path=[page_title],
                    code_blocks=len(fragment.find_all("pre")),
                )
            )
    return sections
