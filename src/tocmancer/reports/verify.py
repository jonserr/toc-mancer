"""Manifest verification: outputs exist, hashes match, manifest untampered."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tocmancer.core.hashes import sha256_file
from tocmancer.output.manifest import compute_manifest_hash


@dataclass(slots=True)
class VerificationResult:
    ok: bool
    manifest: str
    checked_files: int = 0
    missing_files: list[str] = field(default_factory=list)
    modified_files: list[str] = field(default_factory=list)
    manifest_hash_ok: bool = True
    problems: list[str] = field(default_factory=list)

    def to_record(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "manifest": self.manifest,
            "checked_files": self.checked_files,
            "missing_files": self.missing_files,
            "modified_files": self.modified_files,
            "manifest_hash_ok": self.manifest_hash_ok,
            "problems": self.problems,
        }


def verify_manifest(manifest_path: Path) -> VerificationResult:
    result = VerificationResult(ok=True, manifest=str(manifest_path))
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result.ok = False
        result.problems.append(f"Cannot read manifest: {exc}")
        return result

    recorded_hash = manifest.get("manifest_hash")
    if recorded_hash:
        expected = compute_manifest_hash(manifest)
        if expected != recorded_hash:
            result.manifest_hash_ok = False
            result.ok = False
            result.problems.append("Manifest hash mismatch; manifest was modified.")
    else:
        result.problems.append("Manifest predates hashing (no manifest_hash recorded).")

    base_dir = manifest_path.parent
    for artifact in manifest.get("artifacts", []):
        rel_path = artifact.get("path")
        recorded = artifact.get("content_hash")
        if not rel_path:
            continue
        result.checked_files += 1
        file_path = base_dir / rel_path
        if not file_path.exists():
            result.missing_files.append(rel_path)
            result.ok = False
            continue
        if recorded and sha256_file(file_path) != recorded:
            result.modified_files.append(rel_path)
            result.ok = False
    return result


def render_verification(result: VerificationResult) -> str:
    lines = [
        f"Manifest: {result.manifest}",
        f"Manifest hash: {'ok' if result.manifest_hash_ok else 'MISMATCH'}",
        f"Output files checked: {result.checked_files}",
        f"Missing files: {len(result.missing_files)}",
        f"Modified files: {len(result.modified_files)}",
    ]
    lines.extend(f"- missing: {path}" for path in result.missing_files)
    lines.extend(f"- modified: {path}" for path in result.modified_files)
    lines.extend(f"- {problem}" for problem in result.problems)
    lines.append("VERIFIED" if result.ok else "VERIFICATION FAILED")
    return "\n".join(lines)
