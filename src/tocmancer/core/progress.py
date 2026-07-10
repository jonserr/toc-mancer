"""Lightweight progress reporting.

Plain lines on stderr: readable in a terminal, in ``docker run`` output, and in
CI logs, with no extra dependencies and no assumptions about a TTY. Artifacts
and machine-readable results stay on stdout; progress never mixes with them.
"""

from __future__ import annotations

import sys
from typing import TextIO


class Progress:
    """Line-based progress reporter. Disabled instances swallow all output."""

    def __init__(self, *, enabled: bool = True, stream: TextIO | None = None) -> None:
        self.enabled = enabled
        self._stream = stream

    def step(self, message: str) -> None:
        """Report a phase change, e.g. 'Discovered 42 pages via sitemap'."""
        self._emit(f"* {message}")

    def page(self, index: int, total: int, label: str) -> None:
        """Report one unit of work inside a counted loop."""
        width = len(str(total))
        self._emit(f"  [{index:>{width}}/{total}] {label}")

    def _emit(self, message: str) -> None:
        if not self.enabled:
            return
        stream = self._stream if self._stream is not None else sys.stderr
        print(message, file=stream, flush=True)


NULL_PROGRESS = Progress(enabled=False)
