"""Manifest verification: valid, missing, modified, and tampered manifests."""

import json
from pathlib import Path

from tocmancer.core.models import ArtifactResult
from tocmancer.output.manifest import write_manifest
from tocmancer.reports.verify import verify_manifest


def _manifest_with_artifact(tmp_path: Path, body: str = "# Docs\n") -> Path:
    artifact = tmp_path / "docs.md"
    artifact.write_text(body, encoding="utf-8")
    from tocmancer.core.hashes import sha256_file

    manifest_path = tmp_path / "docs_manifest.json"
    write_manifest(
        manifest_path,
        mode="docs",
        name="docs",
        status="success",
        artifacts=[ArtifactResult(path=artifact, format="md", content_hash=sha256_file(artifact))],
        out_dir=tmp_path,
        confidence=0.9,
    )
    return manifest_path


def test_valid_manifest_verifies(tmp_path: Path) -> None:
    manifest_path = _manifest_with_artifact(tmp_path)
    result = verify_manifest(manifest_path)
    assert result.ok
    assert result.checked_files == 1
    assert result.manifest_hash_ok


def test_missing_output_file_fails(tmp_path: Path) -> None:
    manifest_path = _manifest_with_artifact(tmp_path)
    (tmp_path / "docs.md").unlink()
    result = verify_manifest(manifest_path)
    assert not result.ok
    assert result.missing_files == ["docs.md"]


def test_modified_output_file_fails(tmp_path: Path) -> None:
    manifest_path = _manifest_with_artifact(tmp_path)
    (tmp_path / "docs.md").write_text("# Docs\ntampered\n", encoding="utf-8")
    result = verify_manifest(manifest_path)
    assert not result.ok
    assert result.modified_files == ["docs.md"]


def test_tampered_manifest_hash_fails(tmp_path: Path) -> None:
    manifest_path = _manifest_with_artifact(tmp_path)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["confidence"] = 0.01  # change a field but keep the recorded manifest_hash
    manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    result = verify_manifest(manifest_path)
    assert not result.ok
    assert not result.manifest_hash_ok
