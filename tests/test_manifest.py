import json
from pathlib import Path

from typer.testing import CliRunner

from tocmancer.cli import app
from tocmancer.core.errors import FailureCode
from tocmancer.core.models import ArtifactResult
from tocmancer.output.manifest import write_manifest


def test_success_manifest_contains_artifacts(tmp_path: Path) -> None:
    artifact = tmp_path / "docs.md"
    artifact.write_text("# Docs\n", encoding="utf-8")
    manifest_path = tmp_path / "manifest.json"
    write_manifest(
        manifest_path,
        mode="docs",
        name="docs",
        status="success",
        artifacts=[ArtifactResult(path=artifact, format="md", content_hash="sha256:abc")],
        out_dir=tmp_path,
        confidence=0.9,
    )
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data["status"] == "success"
    assert data["artifacts"][0]["path"] == "docs.md"


def test_failure_manifest_contains_failure_code(tmp_path: Path) -> None:
    manifest_path = tmp_path / "manifest.json"
    write_manifest(
        manifest_path,
        mode="corpus",
        name="bad",
        status="failed",
        failure_code=FailureCode.UNSUPPORTED_LOCAL_INPUT,
        message="No readable files.",
    )
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data["failure_code"] == "UNSUPPORTED_LOCAL_INPUT"
    assert data["message"] == "No readable files."


def test_cli_exit_code_for_unsupported_corpus(tmp_path: Path) -> None:
    runner = CliRunner()
    bad_input = tmp_path / "missing"
    result = runner.invoke(app, ["corpus", str(bad_input), "--out", str(tmp_path), "--name", "bad"])
    assert result.exit_code == 40
    assert "FAILED corpus" in result.output
