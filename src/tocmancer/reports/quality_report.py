"""Human-readable quality report helpers."""

from __future__ import annotations

from tocmancer.core.models import QualityResult


def render_quality_report(quality: QualityResult) -> str:
    lines = [f"Confidence: {quality.confidence:.3f}", "", "Signals:"]
    for key, value in sorted(quality.signals.items()):
        lines.append(f"- {key}: {value}")
    if quality.issues:
        lines.extend(["", "Issues:"])
        lines.extend(f"- {issue}" for issue in quality.issues)
    return "\n".join(lines)
