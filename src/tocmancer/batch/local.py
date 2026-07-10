"""Local batch executor: command planning for sequential docs compilation.

The actual crawl is driven by the CLI (which calls ``run_docs`` per site) so
this module stays dependency-light and testable without any network access.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tocmancer.batch.config import BatchConfig, BatchSite


def site_docs_command(site: BatchSite, *, out: Path | str) -> list[str]:
    """The equivalent ``tocmancer docs`` argv for one batch site."""
    args = [
        "tocmancer",
        "docs",
        site.url,
        "--format",
        site.format,
        "--out",
        str(out),
        "--name",
        site.name,
    ]
    for pattern in site.include:
        args.extend(["--include", pattern])
    for pattern in site.exclude:
        args.extend(["--exclude", pattern])
    if site.max_pages:
        args.extend(["--max-pages", str(site.max_pages)])
    if site.render_js:
        args.append("--render-js")
    return args


def plan_local_jobs(config: BatchConfig, *, out: Path | str) -> list[dict[str, Any]]:
    """A serialisable plan describing what the local executor would run."""
    return [
        {
            "name": site.name,
            "url": site.url,
            "format": site.format,
            "command": site_docs_command(site, out=out),
        }
        for site in config.sites
    ]
