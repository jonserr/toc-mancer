"""PDF writer backed by WeasyPrint in the official Docker image."""

from __future__ import annotations

from pathlib import Path

from tocmancer.core.hashes import sha256_file
from tocmancer.core.models import ArtifactResult

# Print stylesheet: overrides the on-screen CSS so nothing is clipped on paper.
# Long code lines wrap instead of overflowing, font sizes are standardized for
# A4, and every compiled source page starts on a fresh PDF page.
PDF_STYLE = """
@page {
  size: A4;
  margin: 16mm 14mm 18mm 14mm;
  @bottom-center {
    content: counter(page) " / " counter(pages);
    font-size: 8pt;
    color: #667;
  }
}

body {
  max-width: none;
  margin: 0;
  padding: 0;
  font-size: 10pt;
  line-height: 1.5;
}

h1 { font-size: 17pt; }
h2 { font-size: 14pt; }
h3 { font-size: 12pt; }
h4, h5, h6 { font-size: 10.5pt; }
h1, h2, h3, h4 { page-break-after: avoid; }

article { border-top: none; margin: 0; padding-top: 0; }
article { page-break-before: always; }
article:first-of-type { page-break-before: auto; }

p, li { overflow-wrap: break-word; }

pre, code {
  font-size: 8pt;
  overflow-wrap: anywhere;
}

pre {
  white-space: pre-wrap;
  word-break: break-word;
  overflow: visible;
  background: #f6f8fa;
  border: 0.5pt solid #d8dee4;
  border-radius: 3pt;
  padding: 6pt 7pt;
}

code { white-space: pre-wrap; }

table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  font-size: 8.5pt;
}

th, td {
  border: 0.5pt solid #d8dee4;
  padding: 2.5pt 5pt;
  text-align: left;
  vertical-align: top;
  overflow-wrap: anywhere;
}

img { max-width: 100%; }
"""


def write_pdf(path: Path, html: str) -> ArtifactResult:
    try:
        from weasyprint import CSS, HTML  # type: ignore[import-not-found]

        HTML(string=html).write_pdf(path, stylesheets=[CSS(string=PDF_STYLE)])
    except Exception as exc:  # pragma: no cover - exercised by container capability checks
        raise RuntimeError(
            "PDF output failed. Rebuild the official Docker image and run `tocmancer doctor`: "
            f"{exc}"
        ) from exc
    return ArtifactResult(path=path, format="pdf", content_hash=sha256_file(path))
