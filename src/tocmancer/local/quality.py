"""Quality scoring for local corpus compilation."""

from __future__ import annotations

from tocmancer.core.models import DocumentPart, QualityResult, SkippedItem


def score_local_corpus(
    parts: list[DocumentPart],
    *,
    parsed_files: int,
    candidate_files: int,
    errors: list[dict[str, object]],
    skipped: list[SkippedItem],
) -> QualityResult:
    total_chars = sum(len(part.text.strip()) for part in parts)
    non_empty_ratio = (
        1.0 if not parts else sum(1 for part in parts if part.text.strip()) / len(parts)
    )
    parse_success_rate = 1.0 if candidate_files == 0 else parsed_files / candidate_files
    error_rate = 0.0 if candidate_files == 0 else len(errors) / candidate_files
    unsupported_ratio = (
        0.0
        if (candidate_files + len(skipped)) == 0
        else len(skipped) / (candidate_files + len(skipped))
    )
    confidence = min(
        1.0,
        (0.35 * non_empty_ratio)
        + (0.30 * parse_success_rate)
        + (0.20 * min(total_chars / 1000, 1.0))
        + (0.15 * (1.0 - min(error_rate + unsupported_ratio * 0.25, 1.0))),
    )
    issues: list[str] = []
    if not parts:
        issues.append("No readable document parts were extracted.")
    if errors:
        issues.append(f"{len(errors)} files failed to parse.")
    if skipped:
        issues.append(f"{len(skipped)} files were skipped as unsupported or unknown.")
    return QualityResult(
        confidence=round(confidence, 3),
        signals={
            "parts": len(parts),
            "parsed_files": parsed_files,
            "candidate_files": candidate_files,
            "skipped_files": len(skipped),
            "parse_errors": len(errors),
            "total_extracted_characters": total_chars,
            "non_empty_ratio": round(non_empty_ratio, 3),
            "parse_success_rate": round(parse_success_rate, 3),
        },
        issues=issues,
    )
