"""Create a small synthetic intake folder for demos and tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def create_demo_intake(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "notes").mkdir(exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    (root / "reports").mkdir(exist_ok=True)

    (root / "notes" / "install.md").write_text(
        "# Synthetic Install Notes\n\n"
        "This demo corpus includes Markdown, structured records, tabular data, HTML, "
        "and a tiny text-layer PDF.\n",
        encoding="utf-8",
    )
    (root / "data" / "metrics.csv").write_text(
        "metric,value\npages,42\nrecords,128\n",
        encoding="utf-8",
    )
    records = [
        {"title": "Chunk A", "body": "Synthetic RAG chunk about installation."},
        {"title": "Chunk B", "body": "Synthetic RAG chunk about extraction confidence."},
    ]
    (root / "data" / "records.jsonl").write_text(
        "\n".join(json.dumps(record, sort_keys=True) for record in records) + "\n",
        encoding="utf-8",
    )
    (root / "reports" / "overview.html").write_text(
        "<!doctype html><html><head><title>Overview</title></head>"
        "<body><main><h1>Overview</h1><p>Synthetic HTML report text.</p></main></body></html>\n",
        encoding="utf-8",
    )
    write_text_pdf(root / "reports" / "synthetic.pdf", "Synthetic PDF fixture text")


def write_text_pdf(path: Path, text: str) -> None:
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 24 Tf 72 720 Td ({safe_text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{index} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref_offset = sum(len(chunk) for chunk in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        chunks.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    chunks.append(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    path.write_bytes(b"".join(chunks))


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/demo-intake")
    create_demo_intake(target)
    print(f"Created demo intake at {target}")


if __name__ == "__main__":
    main()
