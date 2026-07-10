"""Incremental crawl cache: fetched pages, validators, and hashes."""

from __future__ import annotations

import json
import re
import shutil
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tocmancer.cache.metadata import CACHE_VERSION
from tocmancer.core.hashes import sha256_text

OLDER_THAN_RE = re.compile(r"^(\d+)\s*d(?:ays?)?$")


def default_cache_dir() -> Path:
    return Path.home() / ".cache" / "tocmancer"


def parse_older_than(value: str) -> int:
    """Parse an age spec like '30d' into days."""
    match = OLDER_THAN_RE.match(value.strip().lower())
    if not match:
        raise ValueError(f"Invalid --older-than value: {value!r} (expected e.g. '30d')")
    return int(match.group(1))


@dataclass(slots=True)
class CacheEntry:
    url: str
    status_code: int | None
    fetched_at: str
    raw_hash: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    extracted_text_hash: str | None = None
    adapter: str = ""
    adapter_version: str = CACHE_VERSION
    selector_config_hash: str = ""
    failure_code: str | None = None
    content_file: str | None = None


class CrawlCache:
    """Filesystem cache keyed by URL hash. One JSON record + one body file per URL."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or default_cache_dir()
        self.pages_dir = self.root / "pages"
        self.pages_dir.mkdir(parents=True, exist_ok=True)

    def _key(self, url: str) -> str:
        return sha256_text(url).removeprefix("sha256:")[:40]

    def _record_path(self, url: str) -> Path:
        return self.pages_dir / f"{self._key(url)}.json"

    def _content_path(self, url: str) -> Path:
        return self.pages_dir / f"{self._key(url)}.html"

    def get(self, url: str) -> CacheEntry | None:
        record_path = self._record_path(url)
        if not record_path.exists():
            return None
        try:
            data = json.loads(record_path.read_text(encoding="utf-8"))
            return CacheEntry(**data)
        except (json.JSONDecodeError, TypeError):
            return None

    def get_content(self, url: str) -> str | None:
        content_path = self._content_path(url)
        if not content_path.exists():
            return None
        return content_path.read_text(encoding="utf-8")

    def put(
        self,
        url: str,
        *,
        status_code: int | None,
        content: str | None = None,
        etag: str | None = None,
        last_modified: str | None = None,
        extracted_text_hash: str | None = None,
        adapter: str = "",
        selector_config_hash: str = "",
        failure_code: str | None = None,
    ) -> CacheEntry:
        content_file = None
        if content is not None:
            self._content_path(url).write_text(content, encoding="utf-8")
            content_file = self._content_path(url).name
        entry = CacheEntry(
            url=url,
            status_code=status_code,
            fetched_at=datetime.now(UTC).isoformat(),
            raw_hash=sha256_text(content) if content is not None else None,
            etag=etag,
            last_modified=last_modified,
            extracted_text_hash=extracted_text_hash,
            adapter=adapter,
            selector_config_hash=selector_config_hash,
            failure_code=failure_code,
            content_file=content_file,
        )
        self._record_path(url).write_text(
            json.dumps(asdict(entry), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return entry

    def stats(self) -> dict[str, Any]:
        records = list(self.pages_dir.glob("*.json"))
        bodies = list(self.pages_dir.glob("*.html"))
        total_bytes = sum(item.stat().st_size for item in [*records, *bodies])
        oldest: str | None = None
        newest: str | None = None
        for record_path in records:
            try:
                fetched = json.loads(record_path.read_text(encoding="utf-8")).get("fetched_at")
            except json.JSONDecodeError:
                continue
            if fetched:
                oldest = fetched if oldest is None or fetched < oldest else oldest
                newest = fetched if newest is None or fetched > newest else newest
        return {
            "cache_dir": str(self.root),
            "cached_pages": len(records),
            "stored_bodies": len(bodies),
            "total_bytes": total_bytes,
            "oldest_entry": oldest,
            "newest_entry": newest,
        }

    def prune(self, *, older_than_days: int | None = None) -> int:
        if older_than_days is None:
            removed = sum(1 for item in self.root.rglob("*") if item.is_file())
            shutil.rmtree(self.root)
            self.pages_dir.mkdir(parents=True, exist_ok=True)
            return removed
        cutoff = time.time() - older_than_days * 86400
        removed = 0
        for record_path in list(self.pages_dir.glob("*.json")):
            if record_path.stat().st_mtime < cutoff:
                body = record_path.with_suffix(".html")
                record_path.unlink()
                removed += 1
                if body.exists():
                    body.unlink()
                    removed += 1
        return removed


def prune_cache(path: Path | None = None, *, older_than_days: int | None = None) -> int:
    cache_dir = path or default_cache_dir()
    if not cache_dir.exists():
        return 0
    return CrawlCache(cache_dir).prune(older_than_days=older_than_days)
