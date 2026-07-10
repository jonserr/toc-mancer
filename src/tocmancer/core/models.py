"""Shared dataclasses used across compiler stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tocmancer.core.errors import FailureCode


@dataclass(slots=True)
class DocumentPart:
    source: str
    type: str
    title: str | None
    text: str
    section: str | None = None
    page: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    content_hash: str | None = None

    def to_jsonl_record(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "source": self.source,
            "type": self.type,
            "text": self.text,
            "content_hash": self.content_hash,
        }
        if self.title:
            record["title"] = self.title
        if self.section:
            record["section"] = self.section
        if self.page is not None:
            record["page"] = self.page
        record.update(self.metadata)
        return {key: value for key, value in record.items() if value is not None}


@dataclass(slots=True)
class ExtractedPage:
    url: str
    title: str
    text: str
    html: str
    markdown: str
    headings: list[str]
    code_blocks: int
    content_hash: str
    source_status: int = 200
    metadata: dict[str, Any] = field(default_factory=dict)
    sections: list[Any] = field(default_factory=list)
    internal_links: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SkippedItem:
    source: str
    reason: str
    code: str | None = None


@dataclass(slots=True)
class DiscoveryResult:
    urls: list[str]
    method: str
    duplicate_count: int = 0
    skipped: list[SkippedItem] = field(default_factory=list)
    toc_confidence: float = 0.0
    sitemap_used: bool = False


@dataclass(slots=True)
class FetchRecord:
    url: str
    status_code: int | None
    final_url: str | None = None
    error: str | None = None
    elapsed_seconds: float | None = None
    redirected: bool = False


@dataclass(slots=True)
class QualityResult:
    confidence: float
    signals: dict[str, Any]
    issues: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ArtifactResult:
    path: Path
    format: str
    content_hash: str


@dataclass(slots=True)
class CompileResult:
    ok: bool
    mode: str
    name: str
    manifest_path: Path
    artifacts: list[ArtifactResult] = field(default_factory=list)
    confidence: float = 0.0
    failure_code: FailureCode | None = None
    message: str = ""
    summary: dict[str, Any] = field(default_factory=dict)
