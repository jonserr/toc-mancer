"""YAML configuration loading."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass(slots=True)
class SiteConfig:
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SelectorConfig:
    toc: list[str] = field(default_factory=list)
    content: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TocMancerConfig:
    site: SiteConfig = field(default_factory=SiteConfig)
    selectors: SelectorConfig = field(default_factory=SelectorConfig)
    adapter: str | None = None


def load_config(path: Path | None) -> TocMancerConfig:
    if path is None:
        return TocMancerConfig()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return config_from_mapping(data)


def config_from_mapping(data: dict) -> TocMancerConfig:
    site = data.get("site") or {}
    selectors = data.get("selectors") or {}
    return TocMancerConfig(
        site=SiteConfig(
            include=list(site.get("include") or []),
            exclude=list(site.get("exclude") or []),
        ),
        selectors=SelectorConfig(
            toc=list(selectors.get("toc") or []),
            content=list(selectors.get("content") or []),
        ),
        adapter=data.get("adapter") or None,
    )
