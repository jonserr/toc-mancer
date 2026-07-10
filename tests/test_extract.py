from pathlib import Path

from tocmancer.config import TocMancerConfig
from tocmancer.web.extract import detect_js_render_required, extract_page

FIXTURES = Path(__file__).parent / "fixtures" / "web"


def test_extract_sphinx_content_removes_navigation() -> None:
    html = (FIXTURES / "sphinx" / "index.html").read_text(encoding="utf-8")
    page = extract_page("https://example.test/docs/index.html", html, config=TocMancerConfig())
    assert page.title == "Sphinx Docs"
    assert "installation, configuration" in page.text
    assert "Other host" not in page.text
    assert page.code_blocks >= 1
    assert page.content_hash.startswith("sha256:")


def test_js_render_required_detection() -> None:
    html = (FIXTURES / "docusaurus" / "sparse.html").read_text(encoding="utf-8")
    evidence = detect_js_render_required(html, "")
    assert evidence.required
    assert "client-side framework marker with sparse static text" in evidence.evidence
