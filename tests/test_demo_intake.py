from pathlib import Path

from scripts.create_demo_intake import create_demo_intake
from tocmancer.local.corpus import compile_corpus


def test_generated_demo_intake_includes_text_layer_pdf(tmp_path: Path) -> None:
    intake = tmp_path / "demo-intake"
    out_dir = tmp_path / "out"
    create_demo_intake(intake)

    result = compile_corpus(intake, out_dir=out_dir, name="demo")

    assert result.ok
    jsonl_artifact = next(artifact for artifact in result.artifacts if artifact.format == "jsonl")
    jsonl_text = jsonl_artifact.path.read_text(encoding="utf-8")
    assert "reports/synthetic.pdf" in jsonl_text
    assert "Synthetic PDF fixture text" in jsonl_text
