"""Tests for corpus output format selection."""

from pathlib import Path

import pytest

from tocmancer.local.corpus import compile_corpus


def _make_intake(tmp_path: Path) -> Path:
    intake = tmp_path / "intake"
    intake.mkdir()
    (intake / "notes.md").write_text(
        "# Notes\n\nEnough corpus text to compile into every output format.\n",
        encoding="utf-8",
    )
    return intake


def test_default_formats_are_md_txt_jsonl(tmp_path: Path) -> None:
    result = compile_corpus(_make_intake(tmp_path), out_dir=tmp_path / "out", name="demo")

    assert result.ok
    assert [artifact.format for artifact in result.artifacts] == ["md", "txt", "jsonl"]


def test_html_format_writes_html_artifact(tmp_path: Path) -> None:
    result = compile_corpus(
        _make_intake(tmp_path),
        out_dir=tmp_path / "out",
        name="demo",
        output_formats=["html"],
    )

    assert result.ok
    (artifact,) = result.artifacts
    assert artifact.format == "html"
    html = artifact.path.read_text(encoding="utf-8")
    assert "<!doctype html>" in html
    assert "Enough corpus text" in html


def test_unknown_format_raises_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported output formats"):
        compile_corpus(
            _make_intake(tmp_path),
            out_dir=tmp_path / "out",
            name="demo",
            output_formats=["epub"],
        )
