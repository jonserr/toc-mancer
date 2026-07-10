"""DOCX parser using python-docx."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_docx(path: Path, root: Path) -> list[DocumentPart]:
    doc = Document(str(path))
    chunks: list[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            chunks.append(text)
    for table in doc.tables:
        for row in table.rows:
            chunks.append(" | ".join(cell.text.strip() for cell in row.cells))
    title = doc.core_properties.title or path.stem.replace("-", " ").replace("_", " ").title()
    return [
        DocumentPart(
            source=relative_posix(path, root),
            type="docx",
            title=title,
            section=title,
            text="\n".join(chunks).strip(),
        )
    ]
