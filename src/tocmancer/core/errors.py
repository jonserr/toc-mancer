"""Failure codes and typed exceptions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class FailureCode(StrEnum):
    ROBOTS_DISALLOWED = "ROBOTS_DISALLOWED"
    HTTP_FORBIDDEN = "HTTP_FORBIDDEN"
    HTTP_RATE_LIMITED = "HTTP_RATE_LIMITED"
    DISCOVERY_FAILED = "DISCOVERY_FAILED"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    JS_RENDER_REQUIRED = "JS_RENDER_REQUIRED"
    UNSUPPORTED_LOCAL_INPUT = "UNSUPPORTED_LOCAL_INPUT"
    PARTIAL_FAILURE = "PARTIAL_FAILURE"


EXIT_CODES: dict[FailureCode, int] = {
    FailureCode.ROBOTS_DISALLOWED: 10,
    FailureCode.HTTP_FORBIDDEN: 11,
    FailureCode.HTTP_RATE_LIMITED: 12,
    FailureCode.DISCOVERY_FAILED: 20,
    FailureCode.EXTRACTION_FAILED: 21,
    FailureCode.LOW_CONFIDENCE: 22,
    FailureCode.JS_RENDER_REQUIRED: 30,
    FailureCode.UNSUPPORTED_LOCAL_INPUT: 40,
    FailureCode.PARTIAL_FAILURE: 50,
}


@dataclass(slots=True)
class TocMancerError(Exception):
    """A user-facing failure with a machine-readable code."""

    code: FailureCode
    message: str
    details: dict[str, object] | None = None

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


def exit_code_for(code: FailureCode | None) -> int:
    if code is None:
        return 0
    return EXIT_CODES[code]
