"""Opt-in browser rendering for JavaScript-heavy documentation.

The official Docker image includes Playwright and Chromium, but rendering only
happens when the user explicitly passes ``--render-js``. The session keeps the
crawl inside documentation boundaries: it reuses one headless Chromium for the
whole crawl, refuses file downloads, blocks media, closes popup windows, and
reports navigations that leave the starting host so the caller can drop them.
"""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from tocmancer.core.errors import FailureCode, TocMancerError
from tocmancer.core.limits import USER_AGENT
from tocmancer.web.url_rules import same_host

# Subresource types that documentation text never needs.
BLOCKED_RESOURCE_TYPES = {"media"}
# Cross-host subresource types that are safe to skip (CSS/JS/XHR stay allowed
# because documentation bundles are often served from CDNs).
BLOCKED_CROSS_HOST_RESOURCE_TYPES = {"media", "image", "font"}

_MISSING_PLAYWRIGHT_MESSAGE = (
    "JavaScript rendering requested, but Playwright is not installed. "
    "Rebuild the official Docker image, which includes Playwright and Chromium."
)


@dataclass(slots=True)
class RenderedPage:
    url: str
    final_url: str
    html: str
    status_code: int | None
    elapsed_seconds: float
    blocked_downloads: list[str] = field(default_factory=list)


def is_browser_rendering_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        return False
    return True


class BrowserSession:
    """A reusable headless-Chromium session for one documentation crawl."""

    def __init__(self, *, timeout: float, user_agent: str = USER_AGENT) -> None:
        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise TocMancerError(
                FailureCode.JS_RENDER_REQUIRED, _MISSING_PLAYWRIGHT_MESSAGE
            ) from exc

        self._error_class = PlaywrightError
        self.timeout_ms = int(max(timeout, 1.0) * 1000)
        self.blocked_downloads: list[str] = []
        try:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            self._context = self._browser.new_context(
                user_agent=user_agent,
                accept_downloads=False,
                java_script_enabled=True,
            )
            self._context.route("**/*", self._route)
        except PlaywrightError as exc:
            self.close()
            raise TocMancerError(
                FailureCode.JS_RENDER_REQUIRED,
                f"Failed to start headless browser: {exc}",
            ) from exc

    def _route(self, route: Any) -> None:
        request = route.request
        resource_type = request.resource_type
        if resource_type in BLOCKED_RESOURCE_TYPES:
            route.abort()
            return
        if resource_type in BLOCKED_CROSS_HOST_RESOURCE_TYPES:
            page_url = request.frame.page.url if request.frame and request.frame.page else ""
            if page_url.startswith("http") and not same_host(request.url, page_url):
                route.abort()
                return
        route.continue_()

    def render(self, url: str) -> RenderedPage:
        start = perf_counter()
        blocked: list[str] = []
        page = self._context.new_page()
        page.on("download", lambda download: blocked.append(download.url))
        page.on("popup", lambda popup: popup.close())
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            # Long-polling pages never reach networkidle; the DOM is already loaded.
            with suppress(self._error_class):
                page.wait_for_load_state("networkidle", timeout=min(self.timeout_ms, 10_000))
            html = page.content()
            final_url = page.url
            status_code = response.status if response else None
        except self._error_class as exc:
            raise TocMancerError(
                FailureCode.JS_RENDER_REQUIRED,
                f"Browser rendering failed for {url}: {exc}",
                {"url": url},
            ) from exc
        finally:
            self.blocked_downloads.extend(blocked)
            page.close()
        if not same_host(final_url, url):
            raise TocMancerError(
                FailureCode.JS_RENDER_REQUIRED,
                f"Rendering navigated off the allowed host: {url} -> {final_url}",
                {"url": url, "final_url": final_url},
            )
        return RenderedPage(
            url=url,
            final_url=final_url,
            html=html,
            status_code=status_code,
            elapsed_seconds=round(perf_counter() - start, 3),
            blocked_downloads=blocked,
        )

    def close(self) -> None:
        # Shutdown must never mask the error that triggered it.
        for attribute in ("_context", "_browser"):
            handle = getattr(self, attribute, None)
            if handle is not None:
                with suppress(Exception):
                    handle.close()
        playwright = getattr(self, "_playwright", None)
        if playwright is not None:
            with suppress(Exception):
                playwright.stop()

    def __enter__(self) -> BrowserSession:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def render_page(url: str, *, timeout: float) -> RenderedPage:
    """Render a single page in a throwaway session (kept for one-shot uses)."""
    with BrowserSession(timeout=timeout) as session:
        return session.render(url)
