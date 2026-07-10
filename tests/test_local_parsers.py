from pathlib import Path

from docx import Document
from openpyxl import Workbook

from tocmancer.local.corpus import compile_corpus
from tocmancer.local.parsers.docx_parser import parse_docx
from tocmancer.local.parsers.pdf_parser import parse_pdf
from tocmancer.local.parsers.spreadsheet_parser import parse_spreadsheet
from tocmancer.local.parsers.structured_parser import parse_structured
from tocmancer.local.scanner import scan_directory

FIXTURES = Path(__file__).parent / "fixtures" / "local"


def test_scan_directory_sorts_supported_and_skips_unsupported() -> None:
    result = scan_directory(FIXTURES)
    names = [path.name for path in result.files]
    assert names == sorted(names)
    assert "install.md" in names
    assert any(item.source == "image.png" for item in result.skipped)


def test_parse_jsonl_and_csv() -> None:
    jsonl_parts = parse_structured(FIXTURES / "records.jsonl", FIXTURES)
    csv_parts = parse_structured(FIXTURES / "table.csv", FIXTURES)
    assert len(jsonl_parts) == 2
    assert jsonl_parts[0].metadata["line"] == 1
    assert csv_parts[0].metadata["rows"] == 2


def test_docx_xlsx_and_pdf_parsers(tmp_path: Path) -> None:
    docx_path = tmp_path / "sample.docx"
    doc = Document()
    doc.core_properties.title = "Sample Docx"
    doc.add_paragraph("DOCX fixture text")
    doc.save(docx_path)

    xlsx_path = tmp_path / "sample.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Data"
    sheet.append(["name", "value"])
    sheet.append(["alpha", 1])
    workbook.save(xlsx_path)

    pdf_path = tmp_path / "sample.pdf"
    _write_text_pdf(pdf_path, "PDF fixture text")

    assert "DOCX fixture text" in parse_docx(docx_path, tmp_path)[0].text
    assert "alpha" in parse_spreadsheet(xlsx_path, tmp_path)[0].text
    assert "PDF fixture text" in parse_pdf(pdf_path, tmp_path)[0].text


def test_compile_corpus_writes_expected_artifacts(tmp_path: Path) -> None:
    result = compile_corpus(FIXTURES, out_dir=tmp_path, name="project-docs")
    assert result.ok
    formats = {artifact.format for artifact in result.artifacts}
    assert formats == {"md", "txt", "jsonl"}
    assert result.manifest_path.exists()
    assert result.confidence > 0.5


def _write_text_pdf(path: Path, text: str) -> None:
    stream = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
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
