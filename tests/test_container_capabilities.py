"""Capabilities guaranteed by the official production/check Docker stages."""

from pathlib import Path

from tocmancer.app import doctor_report
from tocmancer.local.corpus import compile_corpus


def test_doctor_verifies_pdf_and_browser_runtimes() -> None:
    report = doctor_report()

    assert report["pdf_output"] == "available", report.get("pdf_error")
    assert report["js_rendering"] == "available", report.get("browser_error")
    assert report["default_browser_automation"] == "available"


def test_pdf_output_is_available_in_container(tmp_path: Path) -> None:
    intake = tmp_path / "intake"
    intake.mkdir()
    (intake / "notes.md").write_text(
        "# Container PDF\n\nWeasyPrint is part of the production image.\n",
        encoding="utf-8",
    )

    result = compile_corpus(
        intake,
        out_dir=tmp_path / "out",
        name="container-pdf",
        output_formats=["pdf"],
    )

    assert result.ok
    assert result.artifacts[0].path.read_bytes().startswith(b"%PDF")
