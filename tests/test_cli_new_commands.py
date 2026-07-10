"""CLI smoke tests for the newly wired commands."""

import json
from pathlib import Path

from typer.testing import CliRunner

from tocmancer.cli import app

runner = CliRunner()


def test_recipes_list_and_show() -> None:
    listed = runner.invoke(app, ["recipes", "list"])
    assert listed.exit_code == 0
    assert "fastapi" in listed.output

    shown = runner.invoke(app, ["recipes", "show", "fastapi"])
    assert shown.exit_code == 0
    assert "start_url:" in shown.output


def test_recipes_show_unknown_errors() -> None:
    result = runner.invoke(app, ["recipes", "show", "nope"])
    assert result.exit_code != 0


def test_docs_rejects_bad_rag_profile() -> None:
    result = runner.invoke(app, ["docs", "https://x/", "--rag-profile", "bogus"])
    assert result.exit_code != 0
    assert "rag-profile" in result.output


def test_docs_rejects_bad_log_format() -> None:
    result = runner.invoke(app, ["docs", "https://x/", "--log-format", "yaml"])
    assert result.exit_code != 0


def test_corpus_rejects_docs_only_search_index_format(tmp_path: Path) -> None:
    intake = tmp_path / "intake"
    intake.mkdir()
    (intake / "notes.md").write_text("# Notes\n\nReadable text.\n", encoding="utf-8")

    result = runner.invoke(app, ["corpus", str(intake), "--format", "search-index"])

    assert result.exit_code != 0
    assert "--format must be one of" in result.output


def _manifests(tmp_path: Path) -> tuple[Path, Path]:
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    base = {"status": "success", "confidence": 0.9, "artifacts": [], "sources": []}
    old.write_text(json.dumps(base), encoding="utf-8")
    changed = dict(base, confidence=0.6, sources=[{"source": "https://x/a", "content_hash": "h"}])
    new.write_text(json.dumps(changed), encoding="utf-8")
    return old, new


def test_diff_text_and_html_out(tmp_path: Path) -> None:
    old, new = _manifests(tmp_path)
    text = runner.invoke(app, ["diff", str(old), str(new), "--format", "text"])
    assert text.exit_code == 0
    assert "Added pages" in text.output

    out = tmp_path / "diff.html"
    html = runner.invoke(app, ["diff", str(old), str(new), "--format", "html", "--out", str(out)])
    assert html.exit_code == 0
    assert out.exists()
    assert "<html" in out.read_text(encoding="utf-8")


def test_cache_stats_missing(tmp_path: Path) -> None:
    result = runner.invoke(app, ["cache", "stats", "--cache-dir", str(tmp_path / "none")])
    assert result.exit_code == 0
    assert "No cache found" in result.output
