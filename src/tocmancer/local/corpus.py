"""Local corpus compilation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from tocmancer.core.errors import FailureCode
from tocmancer.core.hashes import sha256_text
from tocmancer.core.limits import PARTIAL_FAILURE_THRESHOLD
from tocmancer.core.models import ArtifactResult, CompileResult, DocumentPart, SkippedItem
from tocmancer.core.paths import artifact_stem, ensure_output_dir
from tocmancer.core.progress import NULL_PROGRESS, Progress
from tocmancer.local.parsers import parser_for
from tocmancer.local.quality import score_local_corpus
from tocmancer.local.scanner import scan_directory
from tocmancer.output.document import parts_to_html, parts_to_markdown, parts_to_text
from tocmancer.output.html_writer import write_html
from tocmancer.output.jsonl_writer import write_parts_jsonl
from tocmancer.output.manifest import write_manifest
from tocmancer.output.markdown_writer import write_markdown
from tocmancer.output.pdf_writer import write_pdf
from tocmancer.output.text_writer import write_text

DEFAULT_FORMATS = ["md", "txt", "jsonl"]
SUPPORTED_FORMATS = {"md", "txt", "html", "jsonl", "pdf"}


def compile_corpus(
    input_folder: Path,
    *,
    out_dir: Path,
    name: str,
    output_formats: list[str] | None = None,
    now: datetime | None = None,
    progress: Progress | None = None,
) -> CompileResult:
    progress = progress or NULL_PROGRESS
    out_dir = ensure_output_dir(out_dir)
    stem = artifact_stem(name, now)
    manifest_path = out_dir / f"{stem}_manifest.json"
    formats = [fmt.lower() for fmt in (output_formats or DEFAULT_FORMATS)]
    unsupported = sorted(set(formats) - SUPPORTED_FORMATS)
    if unsupported:
        raise ValueError(f"Unsupported output formats: {', '.join(unsupported)}")
    options = {"input_folder": str(input_folder), "formats": formats}
    if not input_folder.exists() or not input_folder.is_dir():
        return _failure(
            manifest_path,
            out_dir=out_dir,
            name=name,
            code=FailureCode.UNSUPPORTED_LOCAL_INPUT,
            message=f"Input folder does not exist or is not a directory: {input_folder}",
            options=options,
        )

    progress.step(f"Scanning {input_folder}")
    scan = scan_directory(input_folder)
    progress.step(f"Parsing {len(scan.files)} candidate files ({len(scan.skipped)} skipped)")
    parts: list[DocumentPart] = []
    parsed_files = 0
    errors: list[dict[str, Any]] = []
    skipped: list[SkippedItem] = list(scan.skipped)

    for index, path in enumerate(scan.files, start=1):
        progress.page(index, len(scan.files), path.relative_to(input_folder).as_posix())
        parser = parser_for(path)
        if parser is None:
            skipped.append(
                SkippedItem(
                    source=path.relative_to(input_folder).as_posix(), reason="unknown input type"
                )
            )
            continue
        try:
            parsed = parser(path, input_folder)
            for part in parsed:
                part.content_hash = sha256_text(part.text)
            if parsed:
                parsed_files += 1
                parts.extend(parsed)
        except Exception as exc:
            errors.append(
                {
                    "source": path.relative_to(input_folder).as_posix(),
                    "error": str(exc),
                    "type": exc.__class__.__name__,
                }
            )

    quality = score_local_corpus(
        parts,
        parsed_files=parsed_files,
        candidate_files=len(scan.files),
        errors=errors,
        skipped=skipped,
    )

    if not parts:
        code = FailureCode.UNSUPPORTED_LOCAL_INPUT
        write_manifest(
            manifest_path,
            mode="corpus",
            name=name,
            status="failed",
            out_dir=out_dir,
            failure_code=code,
            message="No supported local input produced readable text.",
            quality=quality,
            skipped=skipped,
            errors=errors,
            options=options,
        )
        return CompileResult(
            ok=False,
            mode="corpus",
            name=name,
            manifest_path=manifest_path,
            confidence=quality.confidence,
            failure_code=code,
            message="No supported local input produced readable text.",
            summary=quality.signals,
        )

    error_ratio = 0.0 if not scan.files else len(errors) / len(scan.files)
    if error_ratio > PARTIAL_FAILURE_THRESHOLD:
        code = FailureCode.PARTIAL_FAILURE
        write_manifest(
            manifest_path,
            mode="corpus",
            name=name,
            status="failed",
            out_dir=out_dir,
            failure_code=code,
            message="Too many supported files failed to parse.",
            quality=quality,
            sources=_source_records(parts),
            skipped=skipped,
            errors=errors,
            options=options,
        )
        return CompileResult(
            ok=False,
            mode="corpus",
            name=name,
            manifest_path=manifest_path,
            confidence=quality.confidence,
            failure_code=code,
            message="Too many supported files failed to parse.",
            summary=quality.signals,
        )

    progress.step(f"Writing artifacts: {', '.join(formats)}")
    try:
        artifacts = [
            _write_artifact(fmt, out_dir / f"{stem}.{fmt}", parts, name) for fmt in formats
        ]
    except RuntimeError as exc:
        write_manifest(
            manifest_path,
            mode="corpus",
            name=name,
            status="failed",
            out_dir=out_dir,
            failure_code=FailureCode.EXTRACTION_FAILED,
            message=str(exc),
            quality=quality,
            sources=_source_records(parts),
            skipped=skipped,
            errors=errors,
            options=options,
        )
        return CompileResult(
            ok=False,
            mode="corpus",
            name=name,
            manifest_path=manifest_path,
            confidence=quality.confidence,
            failure_code=FailureCode.EXTRACTION_FAILED,
            message=str(exc),
            summary=quality.signals,
        )
    write_manifest(
        manifest_path,
        mode="corpus",
        name=name,
        status="success",
        artifacts=artifacts,
        out_dir=out_dir,
        confidence=quality.confidence,
        quality=quality,
        sources=_source_records(parts),
        skipped=skipped,
        errors=errors,
        options=options,
    )
    return CompileResult(
        ok=True,
        mode="corpus",
        name=name,
        manifest_path=manifest_path,
        artifacts=artifacts,
        confidence=quality.confidence,
        message=(
            f"Compiled {len(parts)} document part{'s' if len(parts) != 1 else ''} "
            f"from {parsed_files} file{'s' if parsed_files != 1 else ''}."
        ),
        summary=quality.signals,
    )


def _write_artifact(fmt: str, path: Path, parts: list[DocumentPart], name: str) -> ArtifactResult:
    if fmt == "md":
        return write_markdown(path, parts_to_markdown(parts, name))
    if fmt == "txt":
        return write_text(path, parts_to_text(parts, name))
    if fmt == "jsonl":
        return write_parts_jsonl(path, parts)
    if fmt == "html":
        return write_html(path, parts_to_html(parts, name))
    if fmt == "pdf":
        return write_pdf(path, parts_to_html(parts, name))
    raise ValueError(f"Unsupported output format: {fmt}")


def _source_records(parts: list[DocumentPart]) -> list[dict[str, Any]]:
    return [
        {
            "source": part.source,
            "type": part.type,
            "title": part.title,
            "section": part.section,
            "page": part.page,
            "content_hash": part.content_hash,
            "characters": len(part.text),
        }
        for part in parts
    ]


def _failure(
    manifest_path: Path,
    *,
    out_dir: Path,
    name: str,
    code: FailureCode,
    message: str,
    options: dict[str, Any],
) -> CompileResult:
    write_manifest(
        manifest_path,
        mode="corpus",
        name=name,
        status="failed",
        out_dir=out_dir,
        failure_code=code,
        message=message,
        options=options,
    )
    return CompileResult(
        ok=False,
        mode="corpus",
        name=name,
        manifest_path=manifest_path,
        failure_code=code,
        message=message,
    )
