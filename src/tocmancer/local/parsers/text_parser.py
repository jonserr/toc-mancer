"""Parser for plain text and developer files."""

from __future__ import annotations

from pathlib import Path

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_text(path: Path, root: Path) -> list[DocumentPart]:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    title = path.stem.replace("_", " ").replace("-", " ").title()
    return [
        DocumentPart(
            source=relative_posix(path, root),
            type=path.suffix.lower().lstrip(".") or "text",
            title=title,
            section=title,
            text=text,
        )
    ]
