"""Offline demo: convert sample HTML, CSV and JSON to Markdown.

Run from the repository root after ``pip install -e .``:

    python examples/demo.py
"""

from __future__ import annotations

from markforge import convert_text

SAMPLES: dict[str, str] = {
    "html": """<html><body><nav>menu noise</nav>
<h1>Product Notes</h1>
<p>Markforge turns <strong>documents</strong> into clean Markdown.</p>
<ul><li>Zero required dependencies</li><li>Ready for RAG pipelines</li></ul>
</body></html>""",
    "csv": "name,role,score\nAda,engineer,9.5\nGrace,scientist,9.8\n",
    "json": '{"project": "markforge", "formats": ["docx", "xlsx", "pptx", "html"]}',
}


def main() -> None:
    """Print each sample conversion."""
    for fmt, sample in SAMPLES.items():
        print(f"===== {fmt} -> markdown =====")
        print(convert_text(sample, fmt), end="")
        print()


if __name__ == "__main__":
    main()
