from tocmancer.core.hashes import sha256_text
from tocmancer.core.models import DiscoveryResult, ExtractedPage, FetchRecord
from tocmancer.web.quality import score_hosted_docs


def _page(url: str, text: str) -> ExtractedPage:
    return ExtractedPage(
        url=url,
        title=url.rsplit("/", 1)[-1],
        text=text,
        html=f"<article><h1>{url}</h1><p>{text}</p><pre><code>x</code></pre></article>",
        markdown=text,
        headings=["Heading"],
        code_blocks=1,
        content_hash=sha256_text(text),
        metadata={"nav_footer_contamination_ratio": 0.05},
    )


def test_high_quality_docs_score_above_threshold() -> None:
    pages = [
        _page(f"https://example.test/docs/{idx}.html", "reliable text " * 80) for idx in range(3)
    ]
    discovery = DiscoveryResult(
        urls=[page.url for page in pages], method="adapter:sphinx", toc_confidence=1.0
    )
    records = [FetchRecord(url=page.url, status_code=200) for page in pages]
    quality = score_hosted_docs(pages, discovery=discovery, fetch_records=records)
    assert quality.confidence >= 0.8
    assert quality.signals["fetch_success_rate"] == 1.0


def test_sparse_docs_score_reports_issues() -> None:
    pages = [_page("https://example.test/docs/index.html", "short")]
    discovery = DiscoveryResult(urls=[pages[0].url], method="fallback:shallow", toc_confidence=0.15)
    quality = score_hosted_docs(
        pages, discovery=discovery, fetch_records=[FetchRecord(url=pages[0].url, status_code=200)]
    )
    assert quality.confidence < 0.8
    assert "Only one documentation page was discovered." in quality.issues
