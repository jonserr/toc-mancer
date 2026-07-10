"""Deterministic local folder scanner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tocmancer.core.models import SkippedItem
from tocmancer.local.parsers import PARSERS

UNSUPPORTED_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".tiff",
    ".webp",
    ".doc",
    ".xls",
    ".ppt",
    ".mp3",
    ".mp4",
    ".mov",
    ".wav",
    ".zip",
    ".tar",
    ".gz",
}


@dataclass(slots=True)
class ScanResult:
    files: list[Path]
    skipped: list[SkippedItem]


def scan_directory(root: Path) -> ScanResult:
    files: list[Path] = []
    skipped: list[SkippedItem] = []
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        if path.is_dir():
            continue
        suffix = path.suffix.lower()
        if suffix in PARSERS:
            files.append(path)
        elif suffix in UNSUPPORTED_EXTENSIONS:
            skipped.append(
                SkippedItem(
                    source=path.relative_to(root).as_posix(), reason="unsupported input type"
                )
            )
        else:
            skipped.append(
                SkippedItem(source=path.relative_to(root).as_posix(), reason="unknown input type")
            )
    return ScanResult(files=files, skipped=skipped)
