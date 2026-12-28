"""Tests for HTML -> Markdown conversion."""

from markforge import convert_text

PAGE = """
<html><head><title>Ignored</title><style>body{color:red}</style></head>
<body>
<nav><a href="/home">Home nav noise</a></nav>
<script>alert("noise")</script>
<h1>Main &amp; Title</h1>
<p>Hello <strong>bold</strong> and <em>italic</em> and <code>x = 1</code>.
See <a href="https://example.com/docs">the docs</a>.</p>
<img src="chart.png" alt="Sales chart">
<ul><li>One</li><li>Two<ul><li>Nested</li></ul></li></ul>
<ol><li>First</li><li>Second</li></ol>
<blockquote><p>Quoted words</p></blockquote>
<pre class="language-python">print("hi")</pre>
<table><thead><tr><th>Name</th><th>Note</th></tr></thead>
<tbody><tr><td>Ada</td><td>a | b</td></tr></tbody></table>
</body></html>
"""


def test_html_strips_chrome_and_keeps_structure() -> None:
    out = convert_text(PAGE, "html")
    assert "nav noise" not in out
    assert "alert" not in out
    assert "color:red" not in out
    assert "# Main & Title" in out


def test_html_inline_formatting_links_images() -> None:
    out = convert_text(PAGE, "html")
    assert "**bold**" in out
    assert "*italic*" in out
    assert "`x = 1`" in out
    assert "[the docs](https://example.com/docs)" in out
    assert "![Sales chart](chart.png)" in out


def test_html_lists_blockquote_code_table() -> None:
    out = convert_text(PAGE, "html")
    assert "- One" in out
    assert "  - Nested" in out
    assert "1. First" in out and "2. Second" in out
    assert "> Quoted words" in out
    assert '```python\nprint("hi")\n```' in out
    assert "| Name | Note |" in out
    assert r"| Ada | a \| b |" in out


def test_html_fragment_and_anchor_links() -> None:
    out = convert_text('<h2>Sub</h2><p>Jump <a href="#top">up</a></p>', ".htm")
    assert out == "## Sub\n\nJump up\n"


def test_html_unclosed_tags_do_not_crash() -> None:
    out = convert_text("<p>one<p>two<ul><li>a<li>b</ul>", "html")
    assert "one" in out and "two" in out and "- a" in out and "- b" in out
