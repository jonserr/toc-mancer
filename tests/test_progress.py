"""Progress reporting: visible when enabled, silent by default in library use."""

import io
from pathlib import Path

from typer.testing import CliRunner

from tocmancer.cli import app
from tocmancer.core.progress import Progress
from tocmancer.local.corpus import compile_corpus


def _make_intake(tmp_path: Path) -> Path:
    intake = tmp_path / "intake"
    intake.mkdir()
    (intake / "notes.md").write_text("# Notes\n\nCorpus text for progress checks.\n")
    (intake / "more.txt").write_text("More corpus text for progress checks.\n")
    return intake


def test_corpus_progress_reports_phases_and_files(tmp_path: Path) -> None:
    stream = io.StringIO()
    result = compile_corpus(
        _make_intake(tmp_path),
        out_dir=tmp_path / "out",
        name="demo",
        progress=Progress(enabled=True, stream=stream),
    )

    assert result.ok
    output = stream.getvalue()
    assert "Scanning" in output
    assert "Parsing 2 candidate files" in output
    assert "[1/2] more.txt" in output
    assert "[2/2] notes.md" in output
    assert "Writing artifacts: md, txt, jsonl" in output


def test_disabled_progress_writes_nothing(tmp_path: Path) -> None:
    stream = io.StringIO()
    compile_corpus(
        _make_intake(tmp_path),
        out_dir=tmp_path / "out",
        name="demo",
        progress=Progress(enabled=False, stream=stream),
    )
    assert stream.getvalue() == ""


def test_cli_prints_created_paths(tmp_path: Path) -> None:
    runner = CliRunner()
    intake = _make_intake(tmp_path)
    result = runner.invoke(
        app,
        ["corpus", str(intake), "--out", str(tmp_path / "out"), "--name", "demo", "--quiet"],
    )

    assert result.exit_code == 0
    assert "Created (md):" in result.output
    assert str((tmp_path / "out").resolve()) in result.output
