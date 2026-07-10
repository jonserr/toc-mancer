"""SQLite FTS5 search index output and query helpers."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from tocmancer.core.hashes import sha256_file
from tocmancer.core.models import ArtifactResult
from tocmancer.output.rag_writer import Chunk

_FTS_UNAVAILABLE = (
    "SQLite FTS5 is not available in this Python build; "
    "the search-index format requires FTS5 support."
)


def fts5_available() -> bool:
    try:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE VIRTUAL TABLE probe USING fts5(x)")
        connection.close()
        return True
    except sqlite3.OperationalError:
        return False


def write_search_index(path: Path, chunks: list[Chunk], *, name: str) -> ArtifactResult:
    if not fts5_available():
        raise RuntimeError(_FTS_UNAVAILABLE)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE VIRTUAL TABLE chunks USING fts5("
            "title, heading, text, "
            "id UNINDEXED, source_url UNINDEXED, adapter UNINDEXED, "
            "content_hash UNINDEXED, chunk_index UNINDEXED)"
        )
        connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        connection.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [
                ("name", name),
                ("created_at", datetime.now(UTC).isoformat()),
                ("chunk_count", str(len(chunks))),
            ],
        )
        connection.executemany(
            "INSERT INTO chunks (title, heading, text, id, source_url, adapter, "
            "content_hash, chunk_index) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    chunk.title,
                    chunk.heading,
                    chunk.text,
                    chunk.id,
                    chunk.source_url,
                    str(chunk.metadata.get("adapter", "")),
                    chunk.content_hash,
                    chunk.chunk_index,
                )
                for chunk in chunks
            ],
        )
        connection.commit()
    finally:
        connection.close()
    return ArtifactResult(path=path, format="search-index", content_hash=sha256_file(path))


@dataclass(slots=True)
class SearchHit:
    rank: int
    title: str
    heading: str
    source_url: str
    snippet: str


def search_index(path: Path, query: str, *, limit: int = 10) -> list[SearchHit]:
    if not path.exists():
        raise FileNotFoundError(f"Search index not found: {path}")
    if not fts5_available():
        raise RuntimeError(_FTS_UNAVAILABLE)
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(
            "SELECT title, heading, source_url, "
            "snippet(chunks, 2, '[', ']', ' ... ', 12) AS snip "
            "FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks) LIMIT ?",
            (query, limit),
        ).fetchall()
    finally:
        connection.close()
    return [
        SearchHit(rank=index + 1, title=row[0], heading=row[1], source_url=row[2], snippet=row[3])
        for index, row in enumerate(rows)
    ]


def render_hits(hits: list[SearchHit]) -> str:
    if not hits:
        return "No results."
    lines: list[str] = []
    for hit in hits:
        lines.append(f"{hit.rank}. {hit.title} - {hit.heading}")
        lines.append(f"   {hit.source_url}")
        lines.append(f"   {hit.snippet}")
    return "\n".join(lines)
