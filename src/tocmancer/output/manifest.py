"""Manifest serialization for success and failure cases."""

from __future__ import annotations

import json
import platform as platform_module
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tocmancer import __version__
from tocmancer.core.errors import FailureCode
from tocmancer.core.hashes import sha256_text
from tocmancer.core.limits import USER_AGENT
from tocmancer.core.models import ArtifactResult, QualityResult, SkippedItem


def _artifact_record(artifact: ArtifactResult, out_dir: Path) -> dict[str, Any]:
    return {
        "path": artifact.path.relative_to(out_dir).as_posix(),
        "format": artifact.format,
        "content_hash": artifact.content_hash,
    }


def write_manifest(
    path: Path,
    *,
    mode: str,
    name: str,
    status: str,
    artifacts: list[ArtifactResult] | None = None,
    out_dir: Path | None = None,
    failure_code: FailureCode | None = None,
    message: str = "",
    confidence: float | None = None,
    quality: QualityResult | None = None,
    sources: list[dict[str, Any]] | None = None,
    skipped: list[SkippedItem] | None = None,
    errors: list[dict[str, Any]] | None = None,
    options: dict[str, Any] | None = None,
    adapter: str | None = None,
    robots_checked: bool | None = None,
    extra: dict[str, Any] | None = None,
) -> Path:
    base_dir = out_dir or path.parent
    created_at = datetime.now(UTC).isoformat()
    artifact_records = [_artifact_record(item, base_dir) for item in artifacts or []]
    combined_content_hash = sha256_text(
        "|".join(record["content_hash"] for record in artifact_records)
    )
    manifest: dict[str, Any] = {
        "schema_version": "1.1",
        "tool": "tocmancer",
        "tool_version": __version__,
        "python_version": platform_module.python_version(),
        "platform": f"{sys.platform}-{platform_module.machine()}",
        "user_agent": USER_AGENT,
        "mode": mode,
        "name": name,
        "status": status,
        "created_at": created_at,
        "retrieved_at": created_at,
        "adapter": adapter,
        "robots_checked": robots_checked,
        "failure_code": failure_code.value if failure_code else None,
        "message": message,
        "confidence": confidence,
        "content_hash": combined_content_hash if artifact_records else None,
        "artifacts": artifact_records,
        "sources": sources or [],
        "skipped": [
            {"source": item.source, "reason": item.reason, "code": item.code}
            for item in skipped or []
        ],
        "errors": errors or [],
        "options": options or {},
    }
    if quality:
        manifest["quality"] = {
            "confidence": quality.confidence,
            "signals": quality.signals,
            "issues": quality.issues,
        }
    if extra:
        manifest.update(extra)
    manifest["manifest_hash"] = compute_manifest_hash(manifest)
    path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def compute_manifest_hash(manifest: dict[str, Any]) -> str:
    """Deterministic hash over the manifest with its own hash field blanked."""
    hashable = {key: value for key, value in manifest.items() if key != "manifest_hash"}
    return sha256_text(json.dumps(hashable, sort_keys=True, ensure_ascii=False))
