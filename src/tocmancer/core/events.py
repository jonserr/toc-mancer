"""Structured event logging (text or JSON lines on stderr)."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

EVENT_NAMES = {
    "crawl_started",
    "robots_checked",
    "page_discovered",
    "page_fetched",
    "page_extracted",
    "page_skipped",
    "output_written",
    "crawl_finished",
}


class EventLogger:
    """Emits crawl lifecycle events as text or JSON lines.

    JSON mode is machine-readable (one object per line with an ``event`` name
    and ``timestamp``); text mode is quiet because the human-readable progress
    reporter already covers interactive use.
    """

    def __init__(self, *, log_format: str = "text", stream: TextIO | None = None) -> None:
        if log_format not in {"text", "json"}:
            raise ValueError(f"Unsupported log format: {log_format}")
        self.log_format = log_format
        self._stream = stream

    def emit(self, event: str, **fields: Any) -> None:
        if self.log_format != "json":
            return
        stream = self._stream if self._stream is not None else sys.stderr
        record = {"event": event, "timestamp": datetime.now(UTC).isoformat(), **fields}
        print(json.dumps(record, sort_keys=True, ensure_ascii=False), file=stream, flush=True)


NULL_EVENTS = EventLogger(log_format="text")
