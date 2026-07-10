"""RAG-ready JSONL artifact writer."""

from __future__ import annotations

import json
from pathlib import Path

from tocmancer.core.hashes import sha256_file
from tocmancer.core.models import ArtifactResult, DocumentPart, ExtractedPage


def write_parts_jsonl(path: Path, parts: list[DocumentPart]) -> ArtifactResult:
    with path.open("w", encoding="utf-8") as handle:
        for part in parts:
            handle.write(
                json.dumps(part.to_jsonl_record(), sort_keys=True, ensure_ascii=False) + "\n"
            )
    return ArtifactResult(path=path, format="jsonl", content_hash=sha256_file(path))


def write_pages_jsonl(path: Path, pages: list[ExtractedPage]) -> ArtifactResult:
    with path.open("w", encoding="utf-8") as handle:
        for page in pages:
            record = {
                "source": page.url,
                "type": "html",
                "title": page.title,
                "section": page.title,
                "text": page.text,
                "content_hash": page.content_hash,
                "headings": page.headings,
                "code_blocks": page.code_blocks,
            }
            handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    return ArtifactResult(path=path, format="jsonl", content_hash=sha256_file(path))
