"""Deterministic anchor slugs for consolidated documents."""

from __future__ import annotations

import re


def slugify_anchor(value: str) -> str:
    """GitHub-style anchor slug: lowercase, alphanumerics and hyphens only."""
    clean = re.sub(r"[^\w\s-]", "", value.strip().lower())
    clean = re.sub(r"[\s_]+", "-", clean).strip("-")
    return clean or "section"


class AnchorRegistry:
    """Hands out unique anchors; duplicates get a deterministic numeric suffix."""

    def __init__(self) -> None:
        self._seen: dict[str, int] = {}

    def register(self, value: str) -> str:
        base = slugify_anchor(value)
        count = self._seen.get(base, 0)
        self._seen[base] = count + 1
        if count == 0:
            return base
        return f"{base}-{count}"
