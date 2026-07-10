"""Local file parsers."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from tocmancer.core.models import DocumentPart
from tocmancer.local.parsers.docx_parser import parse_docx
from tocmancer.local.parsers.html_parser import parse_html_file
from tocmancer.local.parsers.markdown_parser import parse_markdown
from tocmancer.local.parsers.notebook_parser import parse_notebook
from tocmancer.local.parsers.pdf_parser import parse_pdf
from tocmancer.local.parsers.spreadsheet_parser import parse_spreadsheet
from tocmancer.local.parsers.structured_parser import parse_structured
from tocmancer.local.parsers.text_parser import parse_text


class Parser(Protocol):
    def __call__(self, path: Path, root: Path) -> list[DocumentPart]: ...


TEXT_EXTENSIONS = {
    ".txt",
    ".rst",
    ".adoc",
    ".log",
    ".py",
    ".r",
    ".sh",
    ".bash",
    ".zsh",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".java",
    ".cpp",
    ".c",
    ".h",
    ".hpp",
    ".go",
    ".rs",
    ".sql",
    ".ini",
    ".cfg",
}

PARSERS: dict[str, Parser] = {
    **{ext: parse_text for ext in TEXT_EXTENSIONS},
    ".md": parse_markdown,
    ".html": parse_html_file,
    ".htm": parse_html_file,
    ".xml": parse_html_file,
    ".json": parse_structured,
    ".jsonl": parse_structured,
    ".yaml": parse_structured,
    ".yml": parse_structured,
    ".toml": parse_structured,
    ".csv": parse_structured,
    ".tsv": parse_structured,
    ".ipynb": parse_notebook,
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".xlsx": parse_spreadsheet,
    ".xlsm": parse_spreadsheet,
}


def parser_for(path: Path) -> Parser | None:
    return PARSERS.get(path.suffix.lower())
