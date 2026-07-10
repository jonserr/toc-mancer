"""User-configured selector adapter."""

from __future__ import annotations

from tocmancer.config import TocMancerConfig
from tocmancer.web.adapters.base import DocumentationAdapter


def custom_adapter_from_config(config: TocMancerConfig) -> DocumentationAdapter | None:
    """Build a custom-selector adapter when the config defines selectors."""
    if not (config.selectors.toc or config.selectors.content):
        return None
    return DocumentationAdapter(
        name="custom-selector",
        marker_selectors=list(config.selectors.toc or config.selectors.content),
        toc_selectors=list(config.selectors.toc),
        content_selectors=list(config.selectors.content),
    )
