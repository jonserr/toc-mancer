"""RAG-ready chunking and JSONL export profiles.

Chunks are derived from heading sections, get stable content-derived IDs,
and keep source URLs and section paths. Profiles reshape the same chunk
records into the field layout each ecosystem expects.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from tocmancer.core.hashes import sha256_file, sha256_text
from tocmancer.core.models import ArtifactResult, ExtractedPage
from tocmancer.core.sections import Section
from tocmancer.core.tokens import approx_token_count

RAG_PROFILES = {"openai", "langchain", "llamaindex", "chroma", "qdrant"}
CHUNK_STRATEGIES = {"heading", "token-window", "code-aware"}
DEFAULT_MAX_TOKENS = 480


@dataclass(slots=True)
class Chunk:
    source_url: str
    title: str
    heading: str
    section_path: list[str]
    text: str
    chunk_index: int = 0
    chunk_total: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        return sha256_text(self.text)

    @property
    def id(self) -> str:
        return sha256_text(f"{self.source_url}|{self.chunk_index}|{self.content_hash}")

    @property
    def token_count(self) -> int:
        return approx_token_count(self.text)

    def to_record(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source_url": self.source_url,
            "title": self.title,
            "section_path": self.section_path,
            "heading": self.heading,
            "text": self.text,
            "token_count": self.token_count,
            "content_hash": self.content_hash,
            "chunk_index": self.chunk_index,
            "chunk_total": self.chunk_total,
            "metadata": self.metadata,
        }


def build_chunks(
    pages: list[ExtractedPage],
    *,
    strategy: str = "heading",
    site: str = "",
    max_tokens: int = DEFAULT_MAX_TOKENS,
    retrieved_at: str | None = None,
) -> list[Chunk]:
    if strategy not in CHUNK_STRATEGIES:
        raise ValueError(f"Unsupported chunk strategy: {strategy}")
    timestamp = retrieved_at or datetime.now(UTC).isoformat()
    chunks: list[Chunk] = []
    for page in pages:
        metadata = {
            "site": site or urlparse(page.url).netloc,
            "adapter": page.metadata.get("adapter", "generic"),
            "language": page.metadata.get("language") or "en",
            "retrieved_at": timestamp,
        }
        page_chunks = _chunk_page(page, strategy=strategy, max_tokens=max_tokens)
        total = len(page_chunks)
        for index, chunk in enumerate(page_chunks):
            chunk.chunk_index = index
            chunk.chunk_total = total
            chunk.metadata = dict(metadata)
        chunks.extend(page_chunks)
    return chunks


def _chunk_page(page: ExtractedPage, *, strategy: str, max_tokens: int) -> list[Chunk]:
    if strategy == "token-window":
        return _token_window_chunks(page, max_tokens=max_tokens)
    sections: list[Section] = page.sections or []
    if not sections:
        return _token_window_chunks(page, max_tokens=max_tokens)
    chunks: list[Chunk] = []
    for section in sections:
        if strategy == "code-aware":
            texts = _pack_blocks(_section_blocks(section), max_tokens=max_tokens)
        else:
            texts = _split_long_text(section.text, max_tokens=max_tokens)
        for text in texts:
            if not text.strip():
                continue
            chunks.append(
                Chunk(
                    source_url=page.url,
                    title=page.title,
                    heading=section.heading,
                    section_path=list(section.section_path),
                    text=text.strip(),
                )
            )
    return chunks


def _token_window_chunks(page: ExtractedPage, *, max_tokens: int) -> list[Chunk]:
    return [
        Chunk(
            source_url=page.url,
            title=page.title,
            heading=page.title,
            section_path=[page.title],
            text=text,
        )
        for text in _split_long_text(page.text, max_tokens=max_tokens, overlap_ratio=0.15)
        if text.strip()
    ]


def _split_long_text(text: str, *, max_tokens: int, overlap_ratio: float = 0.0) -> list[str]:
    """Split on paragraph boundaries into windows of roughly max_tokens."""
    if approx_token_count(text) <= max_tokens:
        return [text]
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    if len(paragraphs) <= 1:
        paragraphs = [part.strip() for part in text.split("\n") if part.strip()]
    windows: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for paragraph in paragraphs:
        tokens = approx_token_count(paragraph)
        if current and current_tokens + tokens > max_tokens:
            windows.append("\n\n".join(current))
            if overlap_ratio > 0 and current:
                keep = current[-1]
                current = [keep]
                current_tokens = approx_token_count(keep)
            else:
                current = []
                current_tokens = 0
        current.append(paragraph)
        current_tokens += tokens
    if current:
        windows.append("\n\n".join(current))
    return windows or [text]


def _section_blocks(section: Section) -> list[tuple[str, str]]:
    """Split a section into (kind, text) blocks where code blocks are atomic."""
    soup = BeautifulSoup(section.html, "lxml")
    body = soup.body or soup
    blocks: list[tuple[str, str]] = []
    for element in body.children:
        if isinstance(element, Tag) and element.name == "pre":
            code_text = element.get_text("\n", strip=False).strip("\n")
            blocks.append(("code", f"```\n{code_text}\n```"))
            continue
        if isinstance(element, Tag) and element.find("pre") is not None:
            for sub in element.children:
                if isinstance(sub, Tag) and sub.name == "pre":
                    code_text = sub.get_text("\n", strip=False).strip("\n")
                    blocks.append(("code", f"```\n{code_text}\n```"))
                else:
                    text = (
                        sub.get_text("\n", strip=True) if isinstance(sub, Tag) else str(sub).strip()
                    )
                    if text:
                        blocks.append(("text", text))
            continue
        text = (
            element.get_text("\n", strip=True) if isinstance(element, Tag) else str(element).strip()
        )
        if text:
            blocks.append(("text", text))
    return blocks


def _pack_blocks(blocks: list[tuple[str, str]], *, max_tokens: int) -> list[str]:
    """Pack blocks into chunks without ever splitting a code block."""
    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for kind, text in blocks:
        tokens = approx_token_count(text)
        if current and current_tokens + tokens > max_tokens:
            chunks.append("\n\n".join(current))
            current = []
            current_tokens = 0
        if kind == "code" and tokens > max_tokens and not current:
            chunks.append(text)  # oversized code block stays whole
            continue
        current.append(text)
        current_tokens += tokens
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def profile_record(chunk: Chunk, profile: str | None) -> dict[str, Any]:
    base = chunk.to_record()
    if profile is None or profile == "openai":
        return base
    flat_metadata = {
        "source_url": base["source_url"],
        "title": base["title"],
        "heading": base["heading"],
        "section_path": base["section_path"],
        "token_count": base["token_count"],
        "content_hash": base["content_hash"],
        "chunk_index": base["chunk_index"],
        "chunk_total": base["chunk_total"],
        **base["metadata"],
    }
    if profile == "langchain":
        return {"page_content": base["text"], "metadata": {"id": base["id"], **flat_metadata}}
    if profile == "llamaindex":
        return {"id_": base["id"], "text": base["text"], "metadata": flat_metadata}
    if profile == "chroma":
        return {"id": base["id"], "document": base["text"], "metadata": flat_metadata}
    if profile == "qdrant":
        return {"id": base["id"], "payload": {"text": base["text"], **flat_metadata}}
    raise ValueError(f"Unsupported RAG profile: {profile}")


def write_rag_jsonl(path: Path, chunks: list[Chunk], *, profile: str | None) -> ArtifactResult:
    lines = [
        json.dumps(profile_record(chunk, profile), ensure_ascii=False, sort_keys=True)
        for chunk in chunks
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ArtifactResult(path=path, format="jsonl", content_hash=sha256_file(path))
