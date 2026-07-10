"""Batch job configuration parsed from a sites YAML file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_FORMAT = "md"


@dataclass(slots=True)
class BatchSite:
    name: str
    url: str
    format: str = DEFAULT_FORMAT
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    max_pages: int | None = None
    render_js: bool = False


@dataclass(slots=True)
class BatchConfig:
    sites: list[BatchSite] = field(default_factory=list)


def _site_from_mapping(data: dict) -> BatchSite:
    name = data.get("name")
    url = data.get("url")
    if not name:
        raise ValueError("Each batch site requires a 'name'.")
    if not url:
        raise ValueError(f"Batch site {name!r} is missing required field: url")
    return BatchSite(
        name=str(name),
        url=str(url),
        format=str(data.get("format") or DEFAULT_FORMAT),
        include=[str(item) for item in data.get("include") or []],
        exclude=[str(item) for item in data.get("exclude") or []],
        max_pages=data.get("max_pages"),
        render_js=bool(data.get("render_js", False)),
    )


def parse_batch_config(data: dict) -> BatchConfig:
    sites = data.get("sites")
    if not isinstance(sites, list) or not sites:
        raise ValueError("Batch config must contain a non-empty 'sites' list.")
    parsed = [_site_from_mapping(item) for item in sites]
    names = [site.name for site in parsed]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"Duplicate site names in batch config: {', '.join(duplicates)}")
    return BatchConfig(sites=parsed)


def load_batch_config(path: Path) -> BatchConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return parse_batch_config(data)
