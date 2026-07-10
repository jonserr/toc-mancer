"""Hosted documentation confidence scoring."""

from __future__ import annotations

from collections import Counter

from tocmancer.core.models import DiscoveryResult, ExtractedPage, FetchRecord, QualityResult


def score_hosted_docs(
    pages: list[ExtractedPage],
    *,
    discovery: DiscoveryResult,
    fetch_records: list[FetchRecord],
    manifest_complete: bool = True,
    output_hash_generated: bool = True,
) -> QualityResult:
    discovered_count = len(discovery.urls)
    duplicate_ratio = (
        0.0
        if discovered_count == 0
        else discovery.duplicate_count / (discovered_count + discovery.duplicate_count)
    )
    successes = [
        record for record in fetch_records if record.status_code and 200 <= record.status_code < 300
    ]
    success_rate = 1.0 if not fetch_records else len(successes) / len(fetch_records)
    status_distribution = Counter(str(record.status_code or "error") for record in fetch_records)
    timeout_count = sum(
        1 for record in fetch_records if record.error and "timeout" in record.error.lower()
    )
    redirect_count = sum(1 for record in fetch_records if record.redirected)
    total_chars = sum(len(page.text) for page in pages)
    heading_count = sum(len(page.headings) for page in pages)
    all_headings = [heading for page in pages for heading in page.headings]
    duplicate_heading_count = len(all_headings) - len(set(all_headings))
    code_block_count = sum(page.code_blocks for page in pages)
    avg_contamination = (
        0.0
        if not pages
        else sum(float(page.metadata.get("nav_footer_contamination_ratio", 0.0)) for page in pages)
        / len(pages)
    )
    title_consistency = (
        0.4 if not pages else min(len({page.title for page in pages}) / len(pages), 1.0)
    )
    non_empty_output = bool(pages and total_chars > 0)

    confidence = (
        0.12 * min(discovered_count / 3, 1.0)
        + 0.10 * (1.0 - min(duplicate_ratio, 1.0))
        + 0.10 * discovery.toc_confidence
        + 0.18 * success_rate
        + 0.16 * min(total_chars / max(len(pages), 1) / 500, 1.0)
        + 0.08 * min(heading_count / max(len(pages), 1), 1.0)
        + 0.05 * min(code_block_count / max(len(pages), 1), 1.0)
        + 0.07 * title_consistency
        + 0.07 * (1.0 - min(avg_contamination, 1.0))
        + 0.04 * float(non_empty_output)
        + 0.02 * float(manifest_complete)
        + 0.01 * float(output_hash_generated)
    )
    issues: list[str] = []
    if discovered_count <= 1:
        issues.append("Only one documentation page was discovered.")
    if success_rate < 0.95:
        issues.append("Fetch success rate is below 95%.")
    if total_chars < 500:
        issues.append("Extracted content is sparse.")
    if avg_contamination > 0.35:
        issues.append("Navigation/footer contamination appears high.")
    if timeout_count:
        issues.append(f"{timeout_count} fetches timed out.")
    return QualityResult(
        confidence=round(min(confidence, 1.0), 3),
        signals={
            "discovered_page_count": discovered_count,
            "duplicate_url_ratio": round(duplicate_ratio, 3),
            "same_prefix_compliance": 1.0,
            "toc_sidebar_confidence": discovery.toc_confidence,
            "sitemap_fallback_status": discovery.sitemap_used,
            "fetch_success_rate": round(success_rate, 3),
            "http_status_distribution": dict(status_distribution),
            "timeout_count": timeout_count,
            "redirect_count": redirect_count,
            "extracted_character_count": total_chars,
            "heading_count": heading_count,
            "duplicate_heading_count": duplicate_heading_count,
            "code_block_count": code_block_count,
            "title_consistency": round(title_consistency, 3),
            "nav_footer_contamination_ratio": round(avg_contamination, 3),
            "output_non_empty": non_empty_output,
            "manifest_complete": manifest_complete,
            "content_hash_generation": output_hash_generated,
        },
        issues=issues,
    )
