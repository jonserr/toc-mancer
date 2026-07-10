"""Documentation adapter registry, detection, and selection."""

from __future__ import annotations

from bs4 import BeautifulSoup

from tocmancer.config import TocMancerConfig
from tocmancer.web.adapters.base import AdapterDetectionResult, DocumentationAdapter
from tocmancer.web.adapters.custom import custom_adapter_from_config
from tocmancer.web.adapters.docusaurus import DOCUSAURUS
from tocmancer.web.adapters.generic import GENERIC
from tocmancer.web.adapters.mkdocs import MKDOCS
from tocmancer.web.adapters.pydata_sphinx import PYDATA_SPHINX
from tocmancer.web.adapters.readthedocs import READTHEDOCS
from tocmancer.web.adapters.sphinx import SPHINX

__all__ = [
    "ADAPTERS",
    "ADAPTER_NAMES",
    "AdapterDetectionResult",
    "DocumentationAdapter",
    "detect_adapters",
    "select_adapter",
]

ADAPTERS: list[DocumentationAdapter] = [
    PYDATA_SPHINX,
    READTHEDOCS,
    SPHINX,
    MKDOCS,
    DOCUSAURUS,
    GENERIC,
]

ADAPTER_NAMES = {adapter.name for adapter in ADAPTERS} | {"custom-selector"}


def detect_adapters(soup: BeautifulSoup, url: str = "") -> list[AdapterDetectionResult]:
    """Detection results for every framework adapter, best first."""
    results = [adapter.detect(soup, url) for adapter in ADAPTERS if adapter.name != "generic"]
    results.sort(key=lambda result: result.score, reverse=True)
    return results


def select_adapter(
    soup: BeautifulSoup,
    *,
    url: str = "",
    config: TocMancerConfig | None = None,
) -> DocumentationAdapter:
    """Choose the highest-confidence adapter, honoring a config override."""
    override = config.adapter if config else None
    if override:
        if override == "custom-selector":
            custom = custom_adapter_from_config(config) if config else None
            if custom is not None:
                return custom
            raise ValueError(
                "adapter 'custom-selector' requires toc/content selectors in the config file"
            )
        for adapter in ADAPTERS:
            if adapter.name == override:
                return adapter
        raise ValueError(f"Unknown adapter override: {override}")

    results = detect_adapters(soup, url)
    if results and results[0].score > 0:
        best_name = results[0].adapter
        for adapter in ADAPTERS:
            if adapter.name == best_name:
                return adapter
    return GENERIC
