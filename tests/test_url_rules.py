from tocmancer.core.limits import USER_AGENT
from tocmancer.web.url_rules import (
    allowed_by_patterns,
    normalize_url,
    path_prefix,
    resolve_url,
    same_host,
    same_prefix,
)


def test_user_agent_uses_package_version() -> None:
    assert USER_AGENT.startswith("tocmancer/0.3.0 ")
    assert "documentation compiler" in USER_AGENT


def test_normalize_url_removes_fragments_and_sorts_query() -> None:
    assert normalize_url("HTTPS://Example.COM:443/docs/page.html?b=2&a=1#section") == (
        "https://example.com/docs/page.html?a=1&b=2"
    )


def test_resolve_url_deduplicates_fragments() -> None:
    assert resolve_url("https://example.com/docs/index.html", "guide.html#top") == (
        "https://example.com/docs/guide.html"
    )


def test_same_host_and_same_prefix() -> None:
    base = "https://example.com/docs/index.html"
    assert path_prefix(base) == "/docs/"
    assert same_host("https://example.com/docs/install.html", base)
    assert not same_host("https://other.example/docs/install.html", base)
    assert same_prefix("https://example.com/docs/install.html", base)
    assert not same_prefix("https://example.com/blog/install.html", base)


def test_allowed_by_patterns() -> None:
    assert allowed_by_patterns(
        "https://example.com/docs/a.html", include=["/docs/"], exclude=["/blog/"]
    )
    assert not allowed_by_patterns(
        "https://example.com/blog/a.html", include=["/docs/"], exclude=["/blog/"]
    )
    assert not allowed_by_patterns(
        "https://example.com/docs/changelog/a.html", exclude=["/changelog/"]
    )
