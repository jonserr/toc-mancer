"""Parser for Markdown files."""

from __future__ import annotations

import re
from pathlib import Path

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix

HEADING_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def parse_markdown(path: Path, root: Path) -> list[DocumentPart]:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    match = HEADING_RE.search(text)
    title = match.group(1).strip() if match else path.stem.replace("-", " ").title()
    return [
        DocumentPart(
            source=relative_posix(path, root),
            type="markdown",
            title=title,
            section=title,
            text=text,
        )
    ]
