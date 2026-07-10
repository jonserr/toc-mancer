import json
from pathlib import Path

from tocmancer.core.models import DocumentPart
from tocmancer.output.document import parts_to_html, parts_to_markdown, parts_to_text
from tocmancer.output.html_writer import write_html
from tocmancer.output.jsonl_writer import write_parts_jsonl
from tocmancer.output.markdown_writer import write_markdown
from tocmancer.output.text_writer import write_text


def test_output_writers_create_hashes(tmp_path: Path) -> None:
    part = DocumentPart(
        source="notes/install.md",
        type="markdown",
        title="Install Notes",
        section="Install Notes",
        text="Install the package.",
        content_hash="sha256:part",
    )
    md = write_markdown(tmp_path / "out.md", parts_to_markdown([part], "Docs"))
    txt = write_text(tmp_path / "out.txt", parts_to_text([part], "Docs"))
    html = write_html(tmp_path / "out.html", parts_to_html([part], "Docs"))
    jsonl = write_parts_jsonl(tmp_path / "out.jsonl", [part])
    assert all(item.content_hash.startswith("sha256:") for item in [md, txt, html, jsonl])
    record = json.loads((tmp_path / "out.jsonl").read_text(encoding="utf-8"))
    assert record["source"] == "notes/install.md"
