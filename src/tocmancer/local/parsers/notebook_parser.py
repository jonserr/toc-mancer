"""Parser for Jupyter notebooks."""

from __future__ import annotations

import json
from pathlib import Path

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_notebook(path: Path, root: Path) -> list[DocumentPart]:
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    source = relative_posix(path, root)
    title = path.stem.replace("-", " ").replace("_", " ").title()
    parts: list[DocumentPart] = []
    for index, cell in enumerate(data.get("cells", []), start=1):
        cell_type = cell.get("cell_type", "cell")
        source_text = "".join(cell.get("source", [])).strip()
        if not source_text:
            continue
        parts.append(
            DocumentPart(
                source=source,
                type="notebook",
                title=title,
                section=f"{title} {cell_type} cell {index}",
                text=source_text,
                metadata={"cell": index, "cell_type": cell_type},
            )
        )
    return parts
