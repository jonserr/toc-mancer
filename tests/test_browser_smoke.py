"""Real-browser smoke test against a synthetic localhost site.

The test image derives from the production Docker runtime, so Playwright and
Chromium are required. It never touches a public website.
"""

from pathlib import Path


def test_browser_smoke_compiles_synthetic_js_site(tmp_path: Path) -> None:
    from scripts.browser_smoke import SENTINEL, run_smoke

    result = run_smoke(tmp_path, timeout=30)

    assert result.ok, f"{result.failure_code}: {result.message}"
    text = result.artifacts[0].path.read_text(encoding="utf-8")
    assert SENTINEL in text
    assert result.summary["discovered_page_count"] == 3
