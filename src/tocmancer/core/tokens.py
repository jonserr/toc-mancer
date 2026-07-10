"""Approximate token counting without a tokenizer dependency.

Uses the common ~4 characters/token heuristic blended with a word count so
code-heavy and prose-heavy text both land in a sensible range.
"""

from __future__ import annotations


def approx_token_count(text: str) -> int:
    stripped = text.strip()
    if not stripped:
        return 0
    by_chars = len(stripped) / 4
    by_words = len(stripped.split()) * 4 / 3
    return max(1, round((by_chars + by_words) / 2))
