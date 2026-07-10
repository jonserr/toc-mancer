"""Output inspection: headings, code blocks, tables, internal-link health."""

from pathlib import Path

import pytest

from tocmancer.output.inspect_output import inspect_output_file

MARKDOWN = """# Title

<a id="install"></a>
## Install

Some text linking to [Install](#install) and [Missing](#missing).
See also [external](https://example.com/docs).

```python
print("hello")
```

| a | b |
| - | - |
| 1 | 2 |

## Install
Duplicate heading above.
"""

HTML = """<!doctype html>
<html><body>
<h1>Title</h1>
<h2 id="install">Install</h2>
<p><a href="#install">ok</a> <a href="#missing">broken</a>
<a href="https://example.com">ext</a></p>
<pre><code>print("hi")</code></pre>
<table><tr><th>a</th></tr><tr><td>1</td></tr></table>
</body></html>
"""


def test_markdown_inspection(tmp_path: Path) -> None:
    path = tmp_path / "doc.md"
    path.write_text(MARKDOWN, encoding="utf-8")
    inspection = inspect_output_file(path)
    assert inspection.headings == 3
    assert inspection.duplicate_headings == 1
    assert inspection.code_blocks == 1
    assert inspection.tables == 1
    assert inspection.internal_links == 2
    assert inspection.broken_internal_links == 1
    assert inspection.external_links == 1


def test_html_inspection(tmp_path: Path) -> None:
    path = tmp_path / "doc.html"
    path.write_text(HTML, encoding="utf-8")
    inspection = inspect_output_file(path)
    assert inspection.headings == 2
    assert inspection.code_blocks == 1
    assert inspection.tables == 1
    assert inspection.internal_links == 2
    assert inspection.broken_internal_links == 1
    assert inspection.external_links == 1


def test_unsupported_format_raises(tmp_path: Path) -> None:
    path = tmp_path / "doc.txt"
    path.write_text("plain", encoding="utf-8")
    with pytest.raises(ValueError):
        inspect_output_file(path)
