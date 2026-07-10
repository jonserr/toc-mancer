"""URL normalization and crawl boundary rules."""

from __future__ import annotations

from fnmatch import fnmatch
from posixpath import dirname
from urllib.parse import ParseResult, parse_qsl, urlencode, urljoin, urlparse, urlunparse


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower() or "https"
    host = (parsed.hostname or "").lower()
    netloc = host
    if parsed.port and not (
        (scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443)
    ):
        netloc = f"{host}:{parsed.port}"
    path = parsed.path or "/"
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    normalized = ParseResult(scheme, netloc, path, "", query, "")
    return urlunparse(normalized)


def resolve_url(base_url: str, href: str) -> str | None:
    if not href or href.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return None
    return normalize_url(urljoin(base_url, href))


def path_prefix(url: str) -> str:
    path = urlparse(normalize_url(url)).path or "/"
    if path.endswith("/"):
        return path
    base = path.rsplit("/", 1)[-1].lower()
    if base in {"index.html", "index.htm", ""}:
        return dirname(path).rstrip("/") + "/"
    return dirname(path).rstrip("/") + "/"


def same_host(url: str, base_url: str) -> bool:
    left = urlparse(normalize_url(url))
    right = urlparse(normalize_url(base_url))
    return left.scheme in {"http", "https"} and left.netloc == right.netloc


def same_prefix(url: str, base_url: str) -> bool:
    return urlparse(normalize_url(url)).path.startswith(path_prefix(base_url))


def allowed_by_patterns(
    url: str, include: list[str] | None = None, exclude: list[str] | None = None
) -> bool:
    path = urlparse(normalize_url(url)).path
    includes = include or []
    excludes = exclude or []
    if includes and not any(_pattern_matches(path, pattern) for pattern in includes):
        return False
    return not any(_pattern_matches(path, pattern) for pattern in excludes)


def in_default_scope(
    url: str,
    base_url: str,
    *,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
) -> bool:
    return (
        same_host(url, base_url)
        and same_prefix(url, base_url)
        and allowed_by_patterns(url, include=include, exclude=exclude)
    )


def _pattern_matches(path: str, pattern: str) -> bool:
    if any(ch in pattern for ch in "*?[]"):
        return fnmatch(path, pattern)
    return path.startswith(pattern) or pattern in path
