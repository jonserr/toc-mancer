"""Incremental crawl cache: hit/miss, content change, prune, stats, age parsing."""

import os
import time
from pathlib import Path

import pytest

from tocmancer.cache.store import CrawlCache, parse_older_than, prune_cache

URL = "https://example.test/docs/index.html"


def test_cache_miss_then_hit(tmp_path: Path) -> None:
    cache = CrawlCache(tmp_path)
    assert cache.get(URL) is None
    cache.put(URL, status_code=200, content="<html>a</html>", etag="v1")
    entry = cache.get(URL)
    assert entry is not None
    assert entry.status_code == 200
    assert entry.etag == "v1"
    assert cache.get_content(URL) == "<html>a</html>"


def test_changed_content_updates_hash(tmp_path: Path) -> None:
    cache = CrawlCache(tmp_path)
    first = cache.put(URL, status_code=200, content="one")
    second = cache.put(URL, status_code=200, content="two")
    assert first.raw_hash != second.raw_hash
    assert cache.get_content(URL) == "two"


def test_stats_reports_counts(tmp_path: Path) -> None:
    cache = CrawlCache(tmp_path)
    cache.put(URL, status_code=200, content="body")
    stats = cache.stats()
    assert stats["cached_pages"] == 1
    assert stats["stored_bodies"] == 1
    assert stats["total_bytes"] > 0
    assert stats["newest_entry"] is not None


def test_prune_all(tmp_path: Path) -> None:
    cache = CrawlCache(tmp_path)
    cache.put(URL, status_code=200, content="body")
    removed = prune_cache(tmp_path)
    assert removed >= 1
    assert CrawlCache(tmp_path).stats()["cached_pages"] == 0


def test_prune_older_than(tmp_path: Path) -> None:
    cache = CrawlCache(tmp_path)
    cache.put(URL, status_code=200, content="body")
    record = next(cache.pages_dir.glob("*.json"))
    old_time = time.time() - 40 * 86400
    os.utime(record, (old_time, old_time))
    removed = prune_cache(tmp_path, older_than_days=30)
    assert removed >= 1
    assert cache.get(URL) is None


def test_parse_older_than() -> None:
    assert parse_older_than("30d") == 30
    assert parse_older_than("7 days") == 7
    with pytest.raises(ValueError):
        parse_older_than("soon")
