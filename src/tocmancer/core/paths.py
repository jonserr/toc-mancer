"""Path helpers for deterministic artifact names."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path


def slugify_name(value: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "-", value.strip()).strip("-._")
    return clean.lower() or "tocmancer"


def timestamp_utc_minute(now: datetime | None = None) -> str:
    current = now or datetime.now(UTC)
    return current.strftime("%Y-%m-%d_%H%M")


def ensure_output_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def artifact_stem(name: str, now: datetime | None = None) -> str:
    return f"{slugify_name(name)}_{timestamp_utc_minute(now)}"


def relative_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()
