"""Application orchestration for CLI commands."""

from __future__ import annotations

import json
import time
from contextlib import ExitStack
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from tocmancer.cache.store import CrawlCache
from tocmancer.config import TocMancerConfig, load_config
from tocmancer.core.errors import FailureCode
from tocmancer.core.events import EventLogger
from tocmancer.core.limits import CONFIDENCE_THRESHOLD, PARTIAL_FAILURE_THRESHOLD
from tocmancer.core.models import (
    ArtifactResult,
    CompileResult,
    DiscoveryResult,
    FetchRecord,
    QualityResult,
    SkippedItem,
)
from tocmancer.core.paths import artifact_stem, ensure_output_dir
from tocmancer.core.progress import NULL_PROGRESS, Progress
from tocmancer.local.corpus import compile_corpus
from tocmancer.output.document import (
    consolidated_html,
    consolidated_markdown,
    pages_to_text,
)
from tocmancer.output.html_writer import write_html
from tocmancer.output.jsonl_writer import write_pages_jsonl
from tocmancer.output.links import LinkRewriteReport
from tocmancer.output.manifest import write_manifest
from tocmancer.output.markdown_writer import write_markdown
from tocmancer.output.pdf_writer import write_pdf
from tocmancer.output.rag_writer import (
    CHUNK_STRATEGIES,
    RAG_PROFILES,
    build_chunks,
    write_rag_jsonl,
)
from tocmancer.output.search_index import write_search_index
from tocmancer.output.text_writer import write_text
from tocmancer.reports.diff_report import diff_manifests
from tocmancer.reports.inspect_report import build_inspect_report
from tocmancer.web.adapters import select_adapter
from tocmancer.web.discovery import discover_urls
from tocmancer.web.extract import detect_js_render_required, extract_page
from tocmancer.web.fetcher import Fetcher, FetchResponse
from tocmancer.web.quality import score_hosted_docs
from tocmancer.web.render import BrowserSession, is_browser_rendering_available
from tocmancer.web.robots import load_robots_policy
from tocmancer.web.sitemap import parse_sitemap
from tocmancer.web.url_rules import normalize_url, same_host

SUPPORTED_OUTPUT_FORMATS = {"md", "txt", "html", "jsonl", "pdf", "search-index"}
DEFAULT_CORPUS_FORMATS = ["md", "txt", "jsonl"]


def run_corpus(
    input_folder: Path,
    *,
    out_dir: Path,
    name: str,
    output_formats: list[str] | None = None,
    progress: Progress | None = None,
) -> CompileResult:
    return compile_corpus(
        input_folder,
        out_dir=out_dir,
        name=name,
        output_formats=output_formats or DEFAULT_CORPUS_FORMATS,
        progress=progress,
    )


def run_docs(
    url: str,
    *,
    output_format: str,
    out_dir: Path,
    name: str,
    max_pages: int,
    delay: float,
    timeout: float,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    config_path: Path | None = None,
    no_images: bool = False,
    ignore_robots: bool = False,
    render_js: bool = False,
    all_pages: bool = True,
    force: bool = False,
    verbose: bool = False,
    now: datetime | None = None,
    progress: Progress | None = None,
    rag_profile: str | None = None,
    chunk_strategy: str = "heading",
    use_cache: bool = False,
    resume: bool = False,
    cache_dir: Path | None = None,
    log_format: str = "text",
    config_override: TocMancerConfig | None = None,
) -> CompileResult:
    events = EventLogger(log_format=log_format)
    events.emit("crawl_started", url=url, name=name, format=output_format)
    result = _run_docs(
        url,
        output_format=output_format,
        out_dir=out_dir,
        name=name,
        max_pages=max_pages,
        delay=delay,
        timeout=timeout,
        include=include,
        exclude=exclude,
        config_path=config_path,
        no_images=no_images,
        ignore_robots=ignore_robots,
        render_js=render_js,
        all_pages=all_pages,
        force=force,
        verbose=verbose,
        now=now,
        progress=progress,
        rag_profile=rag_profile,
        chunk_strategy=chunk_strategy,
        use_cache=use_cache,
        resume=resume,
        cache_dir=cache_dir,
        events=events,
        config_override=config_override,
    )
    events.emit(
        "crawl_finished",
        ok=result.ok,
        failure_code=result.failure_code.value if result.failure_code else None,
        confidence=result.confidence,
        manifest=str(result.manifest_path),
    )
    return result


def _run_docs(
    url: str,
    *,
    output_format: str,
    out_dir: Path,
    name: str,
    max_pages: int,
    delay: float,
    timeout: float,
    include: list[str] | None,
    exclude: list[str] | None,
    config_path: Path | None,
    no_images: bool,
    ignore_robots: bool,
    render_js: bool,
    all_pages: bool,
    force: bool,
    verbose: bool,
    now: datetime | None,
    progress: Progress | None,
    rag_profile: str | None,
    chunk_strategy: str,
    use_cache: bool,
    resume: bool,
    cache_dir: Path | None,
    events: EventLogger,
    config_override: TocMancerConfig | None = None,
) -> CompileResult:
    progress = progress or NULL_PROGRESS
    output_format = output_format.lower()
    if output_format not in SUPPORTED_OUTPUT_FORMATS:
        raise ValueError(f"Unsupported output format: {output_format}")
    if rag_profile is not None and rag_profile not in RAG_PROFILES:
        raise ValueError(f"Unsupported RAG profile: {rag_profile}")
    if chunk_strategy not in CHUNK_STRATEGIES:
        raise ValueError(f"Unsupported chunk strategy: {chunk_strategy}")
    if rag_profile is not None and output_format not in {"jsonl", "search-index"}:
        output_format = "jsonl"

    out_dir = ensure_output_dir(out_dir)
    stem = artifact_stem(name, now)
    manifest_path = out_dir / f"{stem}_manifest.json"
    config = config_override or load_config(config_path)
    start_url = normalize_url(url)
    cache = CrawlCache(cache_dir) if (use_cache or resume) else None
    options = {
        "url": start_url,
        "format": output_format,
        "max_pages": max_pages,
        "delay": delay,
        "timeout": timeout,
        "include": include or [],
        "exclude": exclude or [],
        "config": str(config_path) if config_path else None,
        "no_images": no_images,
        "ignore_robots": ignore_robots,
        "render_js": render_js,
        "all": all_pages,
        "force": force,
        "rag_profile": rag_profile,
        "chunk_strategy": chunk_strategy,
        "cache": use_cache,
        "resume": resume,
    }
    adapter_name: str | None = None
    robots_checked = not ignore_robots

    def fail(
        code: FailureCode,
        message: str,
        *,
        quality: QualityResult | None = None,
        sources: list[dict[str, Any]] | None = None,
        skipped_items: list[SkippedItem] | None = None,
        errors_list: list[dict[str, Any]] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> CompileResult:
        return _docs_failure(
            manifest_path,
            out_dir=out_dir,
            name=name,
            code=code,
            message=message,
            options=options,
            quality=quality,
            sources=sources,
            skipped=skipped_items,
            errors=errors_list,
            adapter=adapter_name,
            robots_checked=robots_checked,
            extra=extra,
        )

    if render_js and not is_browser_rendering_available():
        return fail(
            FailureCode.JS_RENDER_REQUIRED,
            "JavaScript rendering requested, but Playwright is not installed. "
            "Rebuild the official Docker image, which includes Playwright and Chromium.",
        )

    robots_policy = None
    if not ignore_robots:
        progress.step(f"Checking robots.txt for {start_url}")
        robots_policy = load_robots_policy(start_url, timeout=timeout)
        events.emit(
            "robots_checked",
            robots_url=robots_policy.robots_url,
            allowed=robots_policy.allows(start_url),
        )
        if not robots_policy.allows(start_url):
            return fail(
                FailureCode.ROBOTS_DISALLOWED,
                f"robots.txt disallows fetching {start_url}",
                extra={"robots": asdict(robots_policy.decision_for(start_url))},
            )

    fetch_records: list[FetchRecord] = []
    errors: list[dict[str, Any]] = []
    pages = []
    skipped: list[SkippedItem] = []

    with ExitStack() as stack:
        fetcher = stack.enter_context(Fetcher(timeout=timeout))
        progress.step(f"Fetching start page: {start_url}")
        first, from_cache = _fetch_with_cache(fetcher, cache, start_url, resume=resume)
        fetch_records.append(first.record)
        events.emit(
            "page_fetched",
            url=start_url,
            status=first.record.status_code,
            from_cache=from_cache,
        )
        status_failure = _status_failure(first)
        if status_failure:
            return fail(
                status_failure,
                f"Initial fetch returned HTTP {first.record.status_code}.",
                errors_list=[_fetch_error(first.record)],
            )
        if not first.text:
            return fail(
                FailureCode.EXTRACTION_FAILED,
                "Initial fetch returned no content.",
                errors_list=[_fetch_error(first.record)],
            )
        if first.record.final_url and not same_host(first.record.final_url, start_url):
            return fail(
                FailureCode.DISCOVERY_FAILED,
                f"Start URL redirected off its host to {first.record.final_url}; "
                "rerun tocmancer against the final URL.",
                errors_list=[_fetch_error(first.record)],
            )

        try:
            adapter_name = select_adapter(
                BeautifulSoup(first.text, "lxml"), url=start_url, config=config
            ).name
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

        render_session: BrowserSession | None = None
        if render_js:
            try:
                progress.step("Starting headless Chromium for JavaScript rendering")
                render_session = stack.enter_context(BrowserSession(timeout=timeout))
                first = _render_page_cached(render_session, cache, start_url, resume=resume)
                fetch_records.append(first.record)
            except Exception as exc:
                return fail(
                    FailureCode.JS_RENDER_REQUIRED,
                    str(exc),
                    errors_list=[
                        {"source": start_url, "error": str(exc), "type": exc.__class__.__name__}
                    ],
                )

        if all_pages:
            progress.step("Discovering documentation pages")
            discovery = discover_urls(
                start_url,
                first.text,
                config=config,
                include=include,
                exclude=exclude,
                max_pages=max_pages,
                sitemap_loader=lambda value: _load_sitemap(value, fetcher, fetch_records),
            )
            skipped.extend(discovery.skipped)
            if not discovery.urls:
                return fail(FailureCode.DISCOVERY_FAILED, "No documentation URLs were discovered.")
            progress.step(f"Discovered {len(discovery.urls)} pages via {discovery.method}")
            for discovered_url in discovery.urls:
                events.emit("page_discovered", url=discovered_url, method=discovery.method)
        else:
            discovery = DiscoveryResult(urls=[start_url], method="single-page", toc_confidence=1.0)
            progress.step("Compiling only the requested page (--single)")

        responses = {start_url: first}
        total = len(discovery.urls)
        for index, page_url in enumerate(discovery.urls, start=1):
            if page_url in responses:
                progress.page(index, total, f"{page_url} (start page)")
                continue
            if robots_policy is not None and not robots_policy.allows(page_url):
                progress.page(index, total, f"{page_url} (skipped: robots.txt)")
                events.emit("page_skipped", url=page_url, reason="robots")
                skipped.append(
                    SkippedItem(
                        source=page_url,
                        reason="disallowed by robots.txt",
                        code=FailureCode.ROBOTS_DISALLOWED.value,
                    )
                )
                continue
            if render_session is not None:
                progress.page(index, total, page_url)
                if delay > 0:
                    time.sleep(delay)
                try:
                    response = _render_page_cached(render_session, cache, page_url, resume=resume)
                except Exception as exc:
                    events.emit("page_skipped", url=page_url, reason="render_error")
                    errors.append(
                        {"source": page_url, "error": str(exc), "type": exc.__class__.__name__}
                    )
                    continue
                from_cache = False
            else:
                response, from_cache = _fetch_with_cache(fetcher, cache, page_url, resume=resume)
                label = f"{page_url} (cache)" if from_cache else page_url
                progress.page(index, total, label)
                if not from_cache and delay > 0:
                    time.sleep(delay)
                if response.record.final_url and not same_host(
                    response.record.final_url, start_url
                ):
                    fetch_records.append(response.record)
                    errors.append(
                        {
                            "source": page_url,
                            "error": (
                                f"redirected off the allowed host to {response.record.final_url}"
                            ),
                            "type": "OffHostRedirect",
                        }
                    )
                    continue
            events.emit(
                "page_fetched",
                url=page_url,
                status=response.record.status_code,
                from_cache=from_cache,
            )
            fetch_records.append(response.record)
            responses[page_url] = response

        progress.step(f"Extracting content from {len(responses)} fetched pages")
        js_required = False
        js_evidence: list[str] = []
        for page_url in discovery.urls:
            response = responses.get(page_url)
            if response is None:
                continue
            record = response.record
            if record.error or (record.status_code is not None and record.status_code >= 400):
                errors.append(_fetch_error(record))
                continue
            try:
                extracted = extract_page(
                    page_url, response.text, config=config, no_images=no_images
                )
                extracted.metadata["rendered_with_browser"] = render_js
                evidence = detect_js_render_required(response.text, extracted.text)
                if evidence.required:
                    js_required = True
                    js_evidence.extend(evidence.evidence)
                if extracted.text.strip():
                    extracted.source_status = response.record.status_code or 200
                    pages.append(extracted)
                    events.emit("page_extracted", url=page_url, characters=len(extracted.text))
            except Exception as exc:
                events.emit("page_skipped", url=page_url, reason="extraction_error")
                errors.append(
                    {"source": page_url, "error": str(exc), "type": exc.__class__.__name__}
                )

        if render_session is not None:
            for download_url in dict.fromkeys(render_session.blocked_downloads):
                events.emit("page_skipped", url=download_url, reason="download_blocked")
                skipped.append(
                    SkippedItem(
                        source=download_url,
                        reason="file download blocked during browser rendering",
                        code="DOWNLOAD_BLOCKED",
                    )
                )

    if js_required and (not render_js or not pages or sum(len(page.text) for page in pages) < 500):
        quality = QualityResult(
            confidence=0.0,
            signals={"js_render_evidence": sorted(set(js_evidence)), "extracted_pages": len(pages)},
            issues=["Static HTML appears to require JavaScript rendering."],
        )
        return fail(
            FailureCode.JS_RENDER_REQUIRED,
            "Static extraction is unreliable; JavaScript rendering appears required.",
            quality=quality,
            errors_list=errors,
        )

    if not pages:
        code, message = _empty_crawl_failure(errors)
        return fail(code, message, skipped_items=skipped, errors_list=errors)

    progress.step("Scoring extraction quality")
    quality = score_hosted_docs(pages, discovery=discovery, fetch_records=fetch_records)

    attempted = len(discovery.urls)
    failure_ratio = len(errors) / attempted if attempted else 0.0
    if failure_ratio > PARTIAL_FAILURE_THRESHOLD and not force:
        return fail(
            FailureCode.PARTIAL_FAILURE,
            f"{len(errors)} of {attempted} pages failed to fetch or extract "
            f"({failure_ratio:.0%}); rerun with --force to keep the partial output.",
            quality=quality,
            sources=_page_source_records(pages),
            skipped_items=skipped,
            errors_list=errors,
        )

    if quality.confidence < CONFIDENCE_THRESHOLD and not force:
        return fail(
            FailureCode.LOW_CONFIDENCE,
            f"Confidence {quality.confidence:.3f} is below {CONFIDENCE_THRESHOLD:.2f}; "
            "rerun with --force to write output.",
            quality=quality,
            sources=_page_source_records(pages),
            skipped_items=skipped,
            errors_list=errors,
        )

    progress.step(f"Writing {output_format} artifact")
    artifact_path = out_dir / (
        f"{stem}_index.sqlite" if output_format == "search-index" else f"{stem}.{output_format}"
    )
    try:
        artifact, link_report = _write_docs_artifact(
            output_format,
            artifact_path,
            pages,
            name,
            rag_profile=rag_profile,
            chunk_strategy=chunk_strategy,
        )
    except RuntimeError as exc:
        return fail(
            FailureCode.EXTRACTION_FAILED,
            str(exc),
            quality=quality,
            sources=_page_source_records(pages),
            skipped_items=skipped,
            errors_list=errors,
        )
    events.emit("output_written", path=str(artifact.path), format=artifact.format)
    artifacts = [artifact]
    write_manifest(
        manifest_path,
        mode="docs",
        name=name,
        status="success",
        artifacts=artifacts,
        out_dir=out_dir,
        confidence=quality.confidence,
        quality=quality,
        sources=_page_source_records(pages),
        skipped=skipped,
        errors=errors,
        options=options,
        adapter=adapter_name,
        robots_checked=robots_checked,
        extra={
            "discovery": {"method": discovery.method, "urls": discovery.urls},
            "links": link_report.to_record() if link_report else None,
        },
    )
    return CompileResult(
        ok=True,
        mode="docs",
        name=name,
        manifest_path=manifest_path,
        artifacts=artifacts,
        confidence=quality.confidence,
        message=f"Compiled {len(pages)} documentation page{'s' if len(pages) != 1 else ''}.",
        summary=quality.signals,
    )


def inspect_url(
    url: str,
    *,
    timeout: float,
    max_pages: int,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    config = load_config(config_path)
    normalized = normalize_url(url)
    with Fetcher(timeout=timeout) as fetcher:
        response = fetcher.fetch(normalized)
    if response.record.status_code and response.record.status_code >= 400:
        return {
            "url": normalized,
            "status_code": response.record.status_code,
            "error": response.record.error,
        }
    report = build_inspect_report(
        normalized,
        response.text,
        config=config,
        max_pages=max_pages,
        include=include,
        exclude=exclude,
    )
    report["status_code"] = response.record.status_code
    return report


def quality_report(
    url: str,
    *,
    timeout: float,
    max_pages: int,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    config_path: Path | None = None,
    progress: Progress | None = None,
) -> QualityResult:
    result = run_docs(
        url,
        output_format="jsonl",
        out_dir=Path("/tmp") / "tocmancer-report",
        name="report",
        max_pages=max_pages,
        delay=0,
        timeout=timeout,
        include=include,
        exclude=exclude,
        config_path=config_path,
        all_pages=True,
        force=True,
        now=datetime.now(UTC),
        progress=progress,
    )
    return QualityResult(
        confidence=result.confidence,
        signals=result.summary,
        issues=[] if result.ok else [result.message],
    )


def compare_manifests(old_manifest: Path, new_manifest: Path) -> dict[str, Any]:
    return diff_manifests(old_manifest, new_manifest)


def doctor_report() -> dict[str, Any]:
    from tocmancer.output.search_index import fts5_available

    checks: dict[str, Any] = {
        "python_package": "tocmancer",
        "runtime_model": "Docker-first",
        "ocr": "not installed by project",
    }
    pdf_available = True
    pdf_error: str | None = None
    try:
        from weasyprint import HTML

        rendered_pdf = HTML(string="<p>tocmancer doctor</p>").write_pdf()
        if not rendered_pdf or not rendered_pdf.startswith(b"%PDF"):
            raise RuntimeError("WeasyPrint did not return a valid PDF payload")
    except Exception as exc:
        pdf_available = False
        pdf_error = str(exc)
    checks["pdf_output"] = "available" if pdf_available else "not available"
    if pdf_error:
        checks["pdf_error"] = pdf_error

    browser_available = is_browser_rendering_available()
    browser_error: str | None = None
    if browser_available:
        try:
            with BrowserSession(timeout=5):
                pass
        except Exception as exc:
            browser_available = False
            browser_error = str(exc)
    else:
        browser_error = "Playwright is not installed"
    checks["default_browser_automation"] = "available" if browser_available else "not available"
    checks["js_rendering"] = "available" if browser_available else "not available"
    if browser_error:
        checks["browser_error"] = browser_error
    checks["sqlite_fts5"] = "available" if fts5_available() else "not available"
    return checks


def doctor_url(
    url: str,
    *,
    timeout: float,
    max_pages: int = 50,
) -> dict[str, Any]:
    """Bounded URL preflight: robots, sitemap, framework, extraction viability.

    Makes at most three requests (robots.txt, the start page, and sitemap.xml)
    and never performs a full crawl.
    """
    normalized = normalize_url(url)
    parsed = urlparse(normalized)
    report: dict[str, Any] = {"url": normalized}

    policy = load_robots_policy(normalized, timeout=timeout)
    report["robots"] = {
        "robots_url": policy.robots_url,
        "status_code": policy.status_code,
        "allowed": policy.allows(normalized),
        "deny_all": policy.deny_all,
        "error": policy.error,
    }

    with Fetcher(timeout=timeout) as fetcher:
        response = fetcher.fetch(normalized)
        status = response.record.status_code
        report["fetch"] = {
            "status_code": status,
            "final_url": response.record.final_url,
            "error": response.record.error,
        }
        if not response.text or (status is not None and status >= 400):
            report["static_extraction_viable"] = False
            report["recommended_command"] = None
            report["note"] = "Could not fetch a usable start page for diagnosis."
            return report
        sitemap_records: list[FetchRecord] = []
        sitemap_xml = _load_sitemap(normalized, fetcher, sitemap_records)

    sitemap_urls = parse_sitemap(sitemap_xml) if sitemap_xml else []
    config = TocMancerConfig()
    soup = BeautifulSoup(response.text, "lxml")
    adapter = select_adapter(soup, url=normalized, config=config)
    discovery = discover_urls(
        normalized,
        response.text,
        config=config,
        max_pages=max_pages,
        sitemap_xml=sitemap_xml,
    )
    js_evidence = detect_js_render_required(response.text)
    off_host = bool(
        response.record.final_url and not same_host(response.record.final_url, normalized)
    )

    report.update(
        {
            "framework": adapter.name,
            "adapter": adapter.name,
            "discovery_method": discovery.method,
            "estimated_pages": len(discovery.urls),
            "toc_selectors_detected": discovery.toc_confidence > 0,
            "toc_confidence": discovery.toc_confidence,
            "sample_urls": discovery.urls[:10],
            "sitemap_available": bool(sitemap_xml),
            "sitemap_url_count": len(sitemap_urls),
            "js_render_required": js_evidence.required,
            "js_render_evidence": js_evidence.evidence,
            "static_extraction_viable": not js_evidence.required,
            "canonical_final_url": response.record.final_url or normalized,
            "off_host_redirect": off_host,
        }
    )
    name = (parsed.netloc.split(":")[0] or "docs").replace(".", "-")
    parts = [
        "tocmancer docs",
        f'"{normalized}"',
        "--format md",
        "--out ./out",
        f"--name {name}",
    ]
    if js_evidence.required:
        parts.append("--render-js")
    report["recommended_command"] = " ".join(parts)
    return report


def _fetch_with_cache(
    fetcher: Fetcher,
    cache: CrawlCache | None,
    url: str,
    *,
    resume: bool,
) -> tuple[FetchResponse, bool]:
    """Fetch a URL, honoring the crawl cache when enabled.

    Resume mode serves successfully cached pages without touching the network.
    Plain cache mode revalidates with ETag/Last-Modified and falls back to the
    stored body on HTTP 304.
    """
    if cache is None:
        return fetcher.fetch(url), False
    entry = cache.get(url)
    if resume and entry and entry.status_code == 200:
        content = cache.get_content(url)
        if content is not None:
            record = FetchRecord(url=url, status_code=200, final_url=url)
            return FetchResponse(url=url, text=content, record=record, headers={}), True
    conditional: dict[str, str] = {}
    if entry:
        if entry.etag:
            conditional["If-None-Match"] = entry.etag
        if entry.last_modified:
            conditional["If-Modified-Since"] = entry.last_modified
    response = fetcher.fetch(url, extra_headers=conditional or None)
    status = response.record.status_code
    if status == 304 and entry:
        content = cache.get_content(url)
        if content is not None:
            record = FetchRecord(url=url, status_code=200, final_url=entry.url or url)
            return (
                FetchResponse(url=url, text=content, record=record, headers=response.headers),
                True,
            )
    if status is not None and status < 400 and response.text:
        cache.put(
            url,
            status_code=status,
            content=response.text,
            etag=response.headers.get("etag"),
            last_modified=response.headers.get("last-modified"),
        )
    elif status is not None:
        cache.put(url, status_code=status, failure_code=f"HTTP_{status}")
    return response, False


def _render_page_cached(
    session: BrowserSession,
    cache: CrawlCache | None,
    url: str,
    *,
    resume: bool,
) -> FetchResponse:
    if cache is not None and resume:
        entry = cache.get(url)
        if entry and entry.status_code == 200:
            content = cache.get_content(url)
            if content is not None:
                record = FetchRecord(url=url, status_code=200, final_url=url)
                return FetchResponse(url=url, text=content, record=record, headers={})
    response = _render_fetch_response(session, url)
    if cache is not None and response.record.status_code == 200 and response.text:
        cache.put(url, status_code=200, content=response.text)
    return response


def _load_sitemap(start_url: str, fetcher: Fetcher, records: list[FetchRecord]) -> str | None:
    parsed = urlparse(start_url)
    sitemap_url = urljoin(f"{parsed.scheme}://{parsed.netloc}", "/sitemap.xml")
    response = fetcher.fetch(sitemap_url)
    records.append(response.record)
    if response.record.status_code == 200 and response.text:
        return response.text
    return None


def _render_fetch_response(session: BrowserSession, url: str) -> FetchResponse:
    rendered = session.render(url)
    record = FetchRecord(
        url=url,
        status_code=rendered.status_code,
        final_url=rendered.final_url,
        elapsed_seconds=rendered.elapsed_seconds,
        redirected=rendered.final_url != url,
    )
    return FetchResponse(url=rendered.final_url, text=rendered.html, record=record, headers={})


def _empty_crawl_failure(errors: list[dict[str, Any]]) -> tuple[FailureCode, str]:
    status_codes = [error.get("status_code") for error in errors if error.get("status_code")]
    if status_codes:
        forbidden = sum(1 for status in status_codes if status == 403)
        rate_limited = sum(1 for status in status_codes if status == 429)
        if forbidden and forbidden * 2 >= len(status_codes):
            return (
                FailureCode.HTTP_FORBIDDEN,
                "No content extracted; the site answered most page fetches with HTTP 403.",
            )
        if rate_limited:
            return (
                FailureCode.HTTP_RATE_LIMITED,
                "No content extracted; the site rate-limited page fetches with HTTP 429.",
            )
    return (
        FailureCode.EXTRACTION_FAILED,
        "No pages produced extractable documentation content.",
    )


def _write_docs_artifact(
    output_format: str,
    path: Path,
    pages: list[Any],
    name: str,
    *,
    rag_profile: str | None = None,
    chunk_strategy: str = "heading",
) -> tuple[ArtifactResult, LinkRewriteReport | None]:
    if output_format == "md":
        content, report = consolidated_markdown(pages, name)
        return write_markdown(path, content), report
    if output_format == "txt":
        return write_text(path, pages_to_text(pages, name)), None
    if output_format == "html":
        content, report = consolidated_html(pages, name)
        return write_html(path, content), report
    if output_format == "jsonl":
        if rag_profile is not None:
            chunks = build_chunks(pages, strategy=chunk_strategy, site=name)
            return write_rag_jsonl(path, chunks, profile=rag_profile), None
        return write_pages_jsonl(path, pages), None
    if output_format == "pdf":
        content, report = consolidated_html(pages, name)
        return write_pdf(path, content), report
    if output_format == "search-index":
        chunks = build_chunks(pages, strategy=chunk_strategy, site=name)
        return write_search_index(path, chunks, name=name), None
    raise ValueError(f"Unsupported output format: {output_format}")


def _status_failure(response: FetchResponse) -> FailureCode | None:
    status = response.record.status_code
    if status == 403:
        return FailureCode.HTTP_FORBIDDEN
    if status == 429:
        return FailureCode.HTTP_RATE_LIMITED
    return None


def _fetch_error(record: FetchRecord) -> dict[str, Any]:
    return {
        "source": record.url,
        "status_code": record.status_code,
        "final_url": record.final_url,
        "error": record.error,
    }


def _page_source_records(pages: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "source": page.url,
            "type": "html",
            "title": page.title,
            "content_hash": page.content_hash,
            "characters": len(page.text),
            "headings": list(page.headings),
            "heading_count": len(page.headings),
            "code_blocks": page.code_blocks,
            "status_code": page.source_status,
        }
        for page in pages
    ]


def _docs_failure(
    manifest_path: Path,
    *,
    out_dir: Path,
    name: str,
    code: FailureCode,
    message: str,
    options: dict[str, Any],
    quality: QualityResult | None = None,
    sources: list[dict[str, Any]] | None = None,
    skipped: list[SkippedItem] | None = None,
    errors: list[dict[str, Any]] | None = None,
    adapter: str | None = None,
    robots_checked: bool | None = None,
    extra: dict[str, Any] | None = None,
) -> CompileResult:
    write_manifest(
        manifest_path,
        mode="docs",
        name=name,
        status="failed",
        out_dir=out_dir,
        failure_code=code,
        message=message,
        quality=quality,
        sources=sources,
        skipped=skipped,
        errors=errors,
        options=options,
        adapter=adapter,
        robots_checked=robots_checked,
        extra=extra,
    )
    return CompileResult(
        ok=False,
        mode="docs",
        name=name,
        manifest_path=manifest_path,
        confidence=quality.confidence if quality else 0.0,
        failure_code=code,
        message=message,
        summary=quality.signals if quality else {},
    )


def format_json(data: Any) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
