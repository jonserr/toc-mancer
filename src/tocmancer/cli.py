"""Typer command-line interface."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from tocmancer.app import (
    SUPPORTED_OUTPUT_FORMATS,
    doctor_report,
    doctor_url,
    format_json,
    inspect_url,
    quality_report,
    run_corpus,
    run_docs,
)
from tocmancer.batch import (
    load_batch_config,
    plan_local_jobs,
    render_kubernetes_yaml,
)
from tocmancer.cache.store import CrawlCache, default_cache_dir, parse_older_than, prune_cache
from tocmancer.core.errors import exit_code_for
from tocmancer.core.limits import DEFAULT_DELAY_SECONDS, DEFAULT_MAX_PAGES, DEFAULT_TIMEOUT_SECONDS
from tocmancer.core.progress import Progress
from tocmancer.local.corpus import SUPPORTED_FORMATS as SUPPORTED_CORPUS_OUTPUT_FORMATS
from tocmancer.output.inspect_output import inspect_output_file, render_inspection
from tocmancer.output.rag_writer import CHUNK_STRATEGIES, RAG_PROFILES
from tocmancer.recipes import list_recipes, load_recipe, recipe_command, recipe_config
from tocmancer.reports.diff_report import diff_manifests, render_diff_html, render_diff_text
from tocmancer.reports.verify import render_verification, verify_manifest

app = typer.Typer(help="Lightweight documentation compiler for hosted docs and local corpora.")
cache_app = typer.Typer(help="Cache maintenance commands.")
recipes_app = typer.Typer(help="Reusable documentation recipes.")
app.add_typer(cache_app, name="cache")
app.add_typer(recipes_app, name="recipes")

LOG_FORMATS = {"text", "json"}


@app.command()
def docs(
    url: Annotated[str, typer.Argument(help="Hosted documentation URL.")],
    output_format: Annotated[
        str,
        typer.Option("--format", help="Output format: pdf, md, txt, html, jsonl, or search-index."),
    ] = "md",
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("./out"),
    name: Annotated[str, typer.Option("--name", help="Artifact base name.")] = "docs",
    max_pages: Annotated[
        int, typer.Option("--max-pages", help="Maximum pages to fetch.")
    ] = DEFAULT_MAX_PAGES,
    delay: Annotated[
        float, typer.Option("--delay", help="Delay between page fetches in seconds.")
    ] = DEFAULT_DELAY_SECONDS,
    timeout: Annotated[
        float, typer.Option("--timeout", help="HTTP timeout in seconds.")
    ] = DEFAULT_TIMEOUT_SECONDS,
    include: Annotated[
        list[str] | None, typer.Option("--include", help="Path include pattern.")
    ] = None,
    exclude: Annotated[
        list[str] | None, typer.Option("--exclude", help="Path exclude pattern.")
    ] = None,
    config: Annotated[
        Path | None, typer.Option("--config", help="YAML selector/config file.")
    ] = None,
    rag_profile: Annotated[
        str | None,
        typer.Option("--rag-profile", help="RAG export profile for jsonl/search-index output."),
    ] = None,
    chunk_strategy: Annotated[
        str, typer.Option("--chunk-strategy", help="Chunking strategy for RAG output.")
    ] = "heading",
    cache: Annotated[
        bool, typer.Option("--cache", help="Read/write the incremental crawl cache.")
    ] = False,
    resume: Annotated[
        bool, typer.Option("--resume", help="Serve cached pages to resume a partial crawl.")
    ] = False,
    cache_dir: Annotated[
        Path | None, typer.Option("--cache-dir", help="Cache directory (defaults to ~/.cache).")
    ] = None,
    no_images: Annotated[
        bool, typer.Option("--no-images", help="Drop images from HTML-derived output.")
    ] = False,
    ignore_robots: Annotated[
        bool, typer.Option("--ignore-robots", help="Do not check robots.txt.")
    ] = False,
    render_js: Annotated[
        bool,
        typer.Option(
            "--render-js",
            help="Render pages with the Playwright/Chromium bundled in the Docker image.",
        ),
    ] = False,
    single: Annotated[
        bool,
        typer.Option(
            "--single",
            help="Compile only the given URL. By default the whole documentation section "
            "(same host, same path prefix) is crawled and compiled into one document.",
        ),
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Write output despite low confidence.")
    ] = False,
    log_format: Annotated[
        str, typer.Option("--log-format", help="Event log format on stderr: text or json.")
    ] = "text",
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="Suppress progress output on stderr.")
    ] = False,
    verbose: Annotated[bool, typer.Option("--verbose", help="Print more detail.")] = False,
) -> None:
    output_format = output_format.lower()
    if output_format not in SUPPORTED_OUTPUT_FORMATS:
        raise typer.BadParameter(
            f"--format must be one of {', '.join(sorted(SUPPORTED_OUTPUT_FORMATS))}"
        )
    if rag_profile is not None and rag_profile not in RAG_PROFILES:
        raise typer.BadParameter(f"--rag-profile must be one of {', '.join(sorted(RAG_PROFILES))}")
    if chunk_strategy not in CHUNK_STRATEGIES:
        raise typer.BadParameter(
            f"--chunk-strategy must be one of {', '.join(sorted(CHUNK_STRATEGIES))}"
        )
    if log_format not in LOG_FORMATS:
        raise typer.BadParameter(f"--log-format must be one of {', '.join(sorted(LOG_FORMATS))}")
    result = run_docs(
        url,
        output_format=output_format,
        out_dir=out,
        name=name,
        max_pages=max_pages,
        delay=delay,
        timeout=timeout,
        include=include,
        exclude=exclude,
        config_path=config,
        no_images=no_images,
        ignore_robots=ignore_robots,
        render_js=render_js,
        all_pages=not single,
        force=force,
        verbose=verbose,
        rag_profile=rag_profile,
        chunk_strategy=chunk_strategy,
        use_cache=cache,
        resume=resume,
        cache_dir=cache_dir,
        log_format=log_format,
        progress=Progress(enabled=not quiet),
    )
    _print_result(result)
    if not result.ok:
        raise typer.Exit(exit_code_for(result.failure_code))


@app.command()
def corpus(
    input_folder: Annotated[Path, typer.Argument(help="Local folder of readable files.")],
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("./out"),
    name: Annotated[str, typer.Option("--name", help="Artifact base name.")] = "corpus",
    output_formats: Annotated[
        list[str] | None,
        typer.Option(
            "--format",
            help="Output format (repeatable): md, txt, html, jsonl, or pdf. "
            "Defaults to md, txt, and jsonl.",
        ),
    ] = None,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="Suppress progress output on stderr.")
    ] = False,
) -> None:
    formats = [fmt.lower() for fmt in output_formats or []]
    invalid = sorted(set(formats) - SUPPORTED_CORPUS_OUTPUT_FORMATS)
    if invalid:
        raise typer.BadParameter(
            f"--format must be one of {', '.join(sorted(SUPPORTED_CORPUS_OUTPUT_FORMATS))}"
        )
    result = run_corpus(
        input_folder,
        out_dir=out,
        name=name,
        output_formats=formats or None,
        progress=Progress(enabled=not quiet),
    )
    _print_result(result)
    if not result.ok:
        raise typer.Exit(exit_code_for(result.failure_code))


@app.command()
def inspect(
    url: Annotated[str, typer.Argument(help="Hosted documentation URL.")],
    max_pages: Annotated[
        int, typer.Option("--max-pages", help="Maximum URLs to inspect.")
    ] = DEFAULT_MAX_PAGES,
    timeout: Annotated[
        float, typer.Option("--timeout", help="HTTP timeout in seconds.")
    ] = DEFAULT_TIMEOUT_SECONDS,
    include: Annotated[
        list[str] | None, typer.Option("--include", help="Path include pattern.")
    ] = None,
    exclude: Annotated[
        list[str] | None, typer.Option("--exclude", help="Path exclude pattern.")
    ] = None,
    config: Annotated[
        Path | None, typer.Option("--config", help="YAML selector/config file.")
    ] = None,
) -> None:
    typer.echo(
        format_json(
            inspect_url(
                url,
                timeout=timeout,
                max_pages=max_pages,
                include=include,
                exclude=exclude,
                config_path=config,
            )
        )
    )


@app.command("doctor-url")
def doctor_url_command(
    url: Annotated[str, typer.Argument(help="Hosted documentation URL to diagnose.")],
    max_pages: Annotated[
        int, typer.Option("--max-pages", help="Cap on estimated-page discovery.")
    ] = DEFAULT_MAX_PAGES,
    timeout: Annotated[
        float, typer.Option("--timeout", help="HTTP timeout in seconds.")
    ] = DEFAULT_TIMEOUT_SECONDS,
) -> None:
    """Bounded preflight: robots, sitemap, framework, and extraction viability."""
    typer.echo(format_json(doctor_url(url, timeout=timeout, max_pages=max_pages)))


@app.command("inspect-output")
def inspect_output_command(
    output_file: Annotated[Path, typer.Argument(help="Consolidated .md or .html artifact.")],
    as_json: Annotated[
        bool, typer.Option("--json", help="Emit a machine-readable JSON record.")
    ] = False,
) -> None:
    """Report headings, code blocks, tables, and internal-link health for an artifact."""
    inspection = inspect_output_file(output_file)
    typer.echo(format_json(inspection.to_record()) if as_json else render_inspection(inspection))


@app.command()
def report(
    url: Annotated[str, typer.Argument(help="Hosted documentation URL.")],
    max_pages: Annotated[int, typer.Option("--max-pages", help="Maximum URLs to sample.")] = 25,
    timeout: Annotated[
        float, typer.Option("--timeout", help="HTTP timeout in seconds.")
    ] = DEFAULT_TIMEOUT_SECONDS,
    include: Annotated[
        list[str] | None, typer.Option("--include", help="Path include pattern.")
    ] = None,
    exclude: Annotated[
        list[str] | None, typer.Option("--exclude", help="Path exclude pattern.")
    ] = None,
    config: Annotated[
        Path | None, typer.Option("--config", help="YAML selector/config file.")
    ] = None,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="Suppress progress output on stderr.")
    ] = False,
) -> None:
    from tocmancer.reports.quality_report import render_quality_report

    quality = quality_report(
        url,
        timeout=timeout,
        max_pages=max_pages,
        include=include,
        exclude=exclude,
        config_path=config,
        progress=Progress(enabled=not quiet),
    )
    typer.echo(render_quality_report(quality))


@app.command()
def diff(
    old_manifest: Annotated[Path, typer.Argument(help="Old manifest JSON.")],
    new_manifest: Annotated[Path, typer.Argument(help="New manifest JSON.")],
    output_format: Annotated[
        str, typer.Option("--format", help="Report format: json, text, or html.")
    ] = "json",
    out: Annotated[
        Path | None, typer.Option("--out", help="Write the report to a file instead of stdout.")
    ] = None,
) -> None:
    output_format = output_format.lower()
    if output_format not in {"json", "text", "html"}:
        raise typer.BadParameter("--format must be one of json, text, html")
    diff = diff_manifests(old_manifest, new_manifest)
    if output_format == "json":
        rendered = format_json(diff)
    elif output_format == "text":
        rendered = render_diff_text(diff)
    else:
        rendered = render_diff_html(diff)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered + ("\n" if not rendered.endswith("\n") else ""), encoding="utf-8")
        typer.echo(f"Wrote diff report: {_display_path(out)}")
    else:
        typer.echo(rendered)


@app.command()
def verify(
    manifest: Annotated[Path, typer.Argument(help="Manifest JSON to verify.")],
    as_json: Annotated[
        bool, typer.Option("--json", help="Emit a machine-readable JSON record.")
    ] = False,
) -> None:
    """Check that output files still exist and match the manifest's recorded hashes."""
    result = verify_manifest(manifest)
    typer.echo(format_json(result.to_record()) if as_json else render_verification(result))
    if not result.ok:
        raise typer.Exit(1)


@app.command()
def doctor() -> None:
    typer.echo(format_json(doctor_report()))


@recipes_app.command("list")
def recipes_list(
    as_json: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """List built-in documentation recipes."""
    recipes = list_recipes()
    if as_json:
        typer.echo(
            format_json(
                [
                    {"name": r.name, "start_url": r.start_url, "description": r.description}
                    for r in recipes
                ]
            )
        )
        return
    if not recipes:
        typer.echo("No recipes available.")
        return
    width = max(len(r.name) for r in recipes)
    for recipe in recipes:
        typer.echo(f"{recipe.name:<{width}}  {recipe.description or recipe.start_url}")


@recipes_app.command("show")
def recipes_show(
    name: Annotated[str, typer.Argument(help="Recipe name.")],
) -> None:
    """Show a recipe's scope, selectors, and equivalent command."""
    try:
        recipe = load_recipe(name)
    except KeyError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"name: {recipe.name}")
    if recipe.description:
        typer.echo(f"description: {recipe.description}")
    typer.echo(f"start_url: {recipe.start_url}")
    typer.echo(f"adapter: {recipe.adapter or 'auto'}")
    typer.echo(f"format: {recipe.format}")
    if recipe.include:
        typer.echo(f"include: {', '.join(recipe.include)}")
    if recipe.exclude:
        typer.echo(f"exclude: {', '.join(recipe.exclude)}")
    for kind, selectors in recipe.selectors.items():
        if selectors:
            typer.echo(f"selectors.{kind}: {', '.join(selectors)}")
    if recipe.notes:
        typer.echo(f"notes: {recipe.notes}")
    typer.echo(f"command: {recipe_command(recipe)}")


@recipes_app.command("run")
def recipes_run(
    name: Annotated[str, typer.Argument(help="Recipe name.")],
    output_format: Annotated[
        str | None, typer.Option("--format", help="Override the recipe's output format.")
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("./out"),
    max_pages: Annotated[
        int | None, typer.Option("--max-pages", help="Override the recipe's page cap.")
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Write output despite low confidence.")
    ] = False,
    log_format: Annotated[
        str, typer.Option("--log-format", help="Event log format: text or json.")
    ] = "text",
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="Suppress progress output on stderr.")
    ] = False,
) -> None:
    """Compile a built-in recipe with its baked-in scope and selectors."""
    try:
        recipe = load_recipe(name)
    except KeyError as exc:
        raise typer.BadParameter(str(exc)) from exc
    fmt = (output_format or recipe.format).lower()
    if fmt not in SUPPORTED_OUTPUT_FORMATS:
        raise typer.BadParameter(
            f"--format must be one of {', '.join(sorted(SUPPORTED_OUTPUT_FORMATS))}"
        )
    if log_format not in LOG_FORMATS:
        raise typer.BadParameter(f"--log-format must be one of {', '.join(sorted(LOG_FORMATS))}")
    result = run_docs(
        recipe.start_url,
        output_format=fmt,
        out_dir=out,
        name=recipe.name,
        max_pages=max_pages or recipe.max_pages or DEFAULT_MAX_PAGES,
        delay=DEFAULT_DELAY_SECONDS,
        timeout=DEFAULT_TIMEOUT_SECONDS,
        include=recipe.include or None,
        exclude=recipe.exclude or None,
        render_js=recipe.render_js,
        all_pages=True,
        force=force,
        log_format=log_format,
        config_override=recipe_config(recipe),
        progress=Progress(enabled=not quiet),
    )
    _print_result(result)
    if not result.ok:
        raise typer.Exit(exit_code_for(result.failure_code))


@app.command()
def batch(
    sites_file: Annotated[Path, typer.Argument(help="YAML file listing sites to compile.")],
    executor: Annotated[
        str, typer.Option("--executor", help="Executor: local or kubernetes.")
    ] = "local",
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Plan/emit manifests without running a crawl.")
    ] = False,
    out: Annotated[Path, typer.Option("--out", help="Output directory (local executor).")] = Path(
        "./out"
    ),
    manifest_out: Annotated[
        Path | None,
        typer.Option("--manifest-out", help="Write Kubernetes YAML here instead of stdout."),
    ] = None,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="Suppress progress output on stderr.")
    ] = False,
) -> None:
    """Compile many documentation sites from one sites.yaml file."""
    executor = executor.lower()
    if executor not in {"local", "kubernetes"}:
        raise typer.BadParameter("--executor must be 'local' or 'kubernetes'")
    try:
        config = load_batch_config(sites_file)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc

    if executor == "kubernetes":
        if not dry_run:
            raise typer.BadParameter(
                "The kubernetes executor only supports --dry-run; it emits manifests "
                "for you to review and apply, and never contacts a cluster."
            )
        rendered = render_kubernetes_yaml(config)
        if manifest_out is not None:
            manifest_out.parent.mkdir(parents=True, exist_ok=True)
            manifest_out.write_text(rendered, encoding="utf-8")
            typer.echo(f"Wrote Kubernetes manifests: {_display_path(manifest_out)}")
        else:
            typer.echo(rendered)
        return

    if dry_run:
        for job in plan_local_jobs(config, out=out):
            typer.echo(" ".join(job["command"]))
        return

    failures = 0
    for site in config.sites:
        result = run_docs(
            site.url,
            output_format=site.format,
            out_dir=out,
            name=site.name,
            max_pages=site.max_pages or DEFAULT_MAX_PAGES,
            delay=DEFAULT_DELAY_SECONDS,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            include=site.include or None,
            exclude=site.exclude or None,
            render_js=site.render_js,
            all_pages=True,
            progress=Progress(enabled=not quiet),
        )
        _print_result(result)
        if not result.ok:
            failures += 1
    if failures:
        typer.echo(f"{failures} of {len(config.sites)} sites failed.")
        raise typer.Exit(50)


@cache_app.command("stats")
def cache_stats(
    cache_dir: Annotated[
        Path | None, typer.Option("--cache-dir", help="Cache directory (defaults to ~/.cache).")
    ] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Summarize the incremental crawl cache."""
    root = cache_dir or default_cache_dir()
    if not root.exists():
        typer.echo(f"No cache found at {root}.")
        return
    stats = CrawlCache(root).stats()
    if as_json:
        typer.echo(format_json(stats))
        return
    typer.echo(f"Cache directory: {stats['cache_dir']}")
    typer.echo(f"Cached pages:    {stats['cached_pages']}")
    typer.echo(f"Stored bodies:   {stats['stored_bodies']}")
    typer.echo(f"Total bytes:     {stats['total_bytes']}")
    typer.echo(f"Oldest entry:    {stats['oldest_entry']}")
    typer.echo(f"Newest entry:    {stats['newest_entry']}")


@cache_app.command("prune")
def cache_prune(
    older_than: Annotated[
        str | None,
        typer.Option("--older-than", help="Only remove entries older than e.g. '30d'."),
    ] = None,
    cache_dir: Annotated[
        Path | None, typer.Option("--cache-dir", help="Cache directory (defaults to ~/.cache).")
    ] = None,
) -> None:
    """Remove cached pages (optionally only those older than a threshold)."""
    older_than_days: int | None = None
    if older_than is not None:
        try:
            older_than_days = parse_older_than(older_than)
        except ValueError as exc:
            raise typer.BadParameter(str(exc)) from exc
    removed = prune_cache(cache_dir, older_than_days=older_than_days)
    typer.echo(f"Pruned {removed} cached files.")


def _display_path(path: Path) -> str:
    """Prefer the path as the user sees it (relative to the working directory)."""
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(Path.cwd()))
    except ValueError:
        return str(resolved)


def _print_result(result: object) -> None:
    typer.echo(f"{'OK' if result.ok else 'FAILED'} {result.mode}: {result.message}")
    for artifact in result.artifacts:
        typer.echo(f"Created ({artifact.format}): {_display_path(artifact.path)}")
    typer.echo(f"Manifest: {_display_path(result.manifest_path)}")
    typer.echo(f"Confidence: {result.confidence:.3f}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
