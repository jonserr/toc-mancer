"""XLSX/XLSM parser using openpyxl."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_spreadsheet(path: Path, root: Path) -> list[DocumentPart]:
    workbook = load_workbook(filename=path, data_only=True, read_only=True)
    source = relative_posix(path, root)
    title = path.stem.replace("-", " ").replace("_", " ").title()
    parts: list[DocumentPart] = []
    for sheet in workbook.worksheets:
        lines: list[str] = []
        for row in sheet.iter_rows(values_only=True):
            values = ["" if value is None else str(value) for value in row]
            if any(values):
                lines.append(" | ".join(values))
        if lines:
            parts.append(
                DocumentPart(
                    source=source,
                    type=path.suffix.lower().lstrip("."),
                    title=title,
                    section=sheet.title,
                    text="\n".join(lines),
                    metadata={"sheet": sheet.title},
                )
            )
    workbook.close()
    return parts
