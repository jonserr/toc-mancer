"""Plain-text artifact writer."""

from __future__ import annotations

from pathlib import Path

from tocmancer.core.hashes import sha256_file
from tocmancer.core.models import ArtifactResult


def write_text(path: Path, content: str) -> ArtifactResult:
    path.write_text(content, encoding="utf-8")
    return ArtifactResult(path=path, format="txt", content_hash=sha256_file(path))
