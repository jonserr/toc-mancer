"""Parsers for JSON, YAML, TOML, CSV, TSV, and JSONL."""

from __future__ import annotations

import csv
import json
import tomllib
from pathlib import Path
from typing import Any

import yaml

from tocmancer.core.models import DocumentPart
from tocmancer.core.paths import relative_posix


def parse_structured(path: Path, root: Path) -> list[DocumentPart]:
    suffix = path.suffix.lower()
    source = relative_posix(path, root)
    title = path.stem.replace("-", " ").replace("_", " ").title()
    if suffix == ".jsonl":
        return _parse_jsonl(path, source, title)
    if suffix in {".csv", ".tsv"}:
        return [_parse_delimited(path, source, title, delimiter="\t" if suffix == ".tsv" else ",")]
    data = _load_structured(path, suffix)
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    return [
        DocumentPart(source=source, type=suffix.lstrip("."), title=title, section=title, text=text)
    ]


def _load_structured(path: Path, suffix: str) -> Any:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".json":
        return json.loads(raw)
    if suffix in {".yaml", ".yml"}:
        return yaml.safe_load(raw)
    if suffix == ".toml":
        return tomllib.loads(raw)
    return raw


def _parse_jsonl(path: Path, source: str, title: str) -> list[DocumentPart]:
    parts: list[DocumentPart] = []
    for index, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
    ):
        if not line.strip():
            continue
        data = json.loads(line)
        text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
        parts.append(
            DocumentPart(
                source=source,
                type="jsonl",
                title=title,
                section=f"{title} line {index}",
                text=text,
                metadata={"line": index},
            )
        )
    return parts


def _parse_delimited(path: Path, source: str, title: str, *, delimiter: str) -> DocumentPart:
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        rows = list(csv.reader(handle, delimiter=delimiter))
    lines = [" | ".join(row) for row in rows]
    return DocumentPart(
        source=source,
        type="tsv" if delimiter == "\t" else "csv",
        title=title,
        section=title,
        text="\n".join(lines).strip(),
        metadata={"rows": max(len(rows) - 1, 0)},
    )
