"""Text-layer-only PDF parser."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from tocmancer.core.errors import FailureCode, TocMancerError
from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_pdf(path: Path, root: Path) -> list[DocumentPart]:
    reader = PdfReader(str(path))
    source = relative_posix(path, root)
    title = path.stem.replace("-", " ").replace("_", " ").title()
    parts: list[DocumentPart] = []
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            parts.append(
                DocumentPart(
                    source=source,
                    type="pdf",
                    title=title,
                    section=f"{title} page {index}",
                    page=index,
                    text=text,
                )
            )
    if not parts:
        raise TocMancerError(
            FailureCode.UNSUPPORTED_LOCAL_INPUT,
            "PDF has no extractable text layer; OCR is not supported.",
            {"source": source},
        )
    return parts
