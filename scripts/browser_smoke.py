"""Self-contained browser-rendering smoke test.

Serves a tiny synthetic JavaScript-rendered documentation site on localhost and
compiles it with ``--render-js``. No public website is contacted. It verifies
the Playwright/Chromium runtime bundled in the production Docker image:

    python scripts/browser_smoke.py
"""

from __future__ import annotations

import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SENTINEL = "Hydrated by JavaScript at render time."

PAGES = {
    "index.html": ("Index", "This synthetic site only has content after scripts run."),
    "setup.html": ("Setup", "Install the compiler, then point it at a documentation URL."),
    "usage.html": ("Usage", "Compile hosted documentation into consolidated offline artifacts."),
}


def build_site(root: Path) -> None:
    """Write pages whose static HTML is empty; JavaScript injects all content."""
    nav = "".join(f'<a href="{name}">{title}</a>' for name, (title, _) in PAGES.items())
    for name, (title, blurb) in PAGES.items():
        prose = f"{blurb} {SENTINEL} " + "Plenty of rendered words for extraction confidence. " * 20
        (root / name).write_text(
            f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>{title}</title></head>
<body>
<div id="app"></div>
<script>
document.getElementById("app").innerHTML = [
  '<nav class="sidebar">{nav}</nav>',
  '<main><article><h1>{title}</h1>',
  '<p>{prose}</p>',
  '<pre><code>tocmancer docs http://example.invalid/docs/</code></pre>',
  '</article></main>'
].join("");
</script>
</body>
</html>
""",
            encoding="utf-8",
        )


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:  # noqa: D102
        pass


def serve(root: Path) -> tuple[ThreadingHTTPServer, int]:
    handler = partial(_QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def run_smoke(work_dir: Path | None = None, *, timeout: float = 30.0):
    from tocmancer.app import run_docs

    base = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="tocmancer-smoke-"))
    site_dir = base / "site"
    out_dir = base / "out"
    site_dir.mkdir(parents=True, exist_ok=True)
    build_site(site_dir)
    server, port = serve(site_dir)
    try:
        return run_docs(
            f"http://127.0.0.1:{port}/index.html",
            output_format="md",
            out_dir=out_dir,
            name="browser-smoke",
            max_pages=10,
            delay=0,
            timeout=timeout,
            render_js=True,
            all_pages=True,
        )
    finally:
        server.shutdown()
        server.server_close()


def main() -> int:
    result = run_smoke()
    if not result.ok:
        print(f"FAILED {result.failure_code}: {result.message}")
        return 1
    artifact = result.artifacts[0].path
    text = artifact.read_text(encoding="utf-8")
    if SENTINEL not in text:
        print("FAILED: rendered sentinel text missing from output artifact.")
        return 1
    print(
        "PASS: JavaScript-rendered site compiled "
        f"(confidence {result.confidence:.3f}, artifact {artifact})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
