from pathlib import Path

from tocmancer.config import TocMancerConfig
from tocmancer.web.discovery import discover_urls

FIXTURES = Path(__file__).parent / "fixtures" / "web"


def test_sphinx_sidebar_discovery_uses_adapter_and_scope() -> None:
    html = (FIXTURES / "sphinx" / "index.html").read_text(encoding="utf-8")
    result = discover_urls(
        "https://example.test/docs/index.html",
        html,
        config=TocMancerConfig(),
        max_pages=10,
    )
    assert result.method == "adapter:sphinx"
    assert result.urls == [
        "https://example.test/docs/index.html",
        "https://example.test/docs/install.html",
        "https://example.test/docs/guide.html",
    ]
    assert any(item.reason == "outside crawl scope" for item in result.skipped)


def test_sitemap_discovery_filters_to_same_prefix() -> None:
    html = "<html><main><h1>No nav</h1><p>Content only.</p></main></html>"
    sitemap = (FIXTURES / "sitemap.xml").read_text(encoding="utf-8")
    result = discover_urls(
        "https://example.test/docs/index.html",
        html,
        config=TocMancerConfig(),
        max_pages=10,
        sitemap_xml=sitemap,
    )
    assert result.method == "sitemap"
    assert result.sitemap_used
    assert "https://example.test/docs/install.html" in result.urls
    assert "https://example.test/blog/post.html" not in result.urls


def test_config_selector_discovery() -> None:
    html = """
    <html><body>
      <div class="custom-toc"><a href="intro.html">Intro</a></div>
      <main><h1>Custom</h1></main>
    </body></html>
    """
    config = TocMancerConfig()
    config.selectors.toc.append(".custom-toc a")
    result = discover_urls(
        "https://example.test/docs/index.html", html, config=config, max_pages=10
    )
    assert result.method == "config:selectors"
    assert result.urls[-1] == "https://example.test/docs/intro.html"
