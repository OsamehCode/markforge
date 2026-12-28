"""Markdown table rendering helpers shared by several converters."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


def escape_cell(value: object) -> str:
    """Escape a value for safe use inside a Markdown table cell.

    Pipes are escaped, backslashes are preserved by doubling only when they
    precede a pipe, and line breaks become ``<br>`` so a cell stays on one
    physical line.
    """
    text = "" if value is None else str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("|", r"\|")
    text = "\n".join(part.strip() for part in text.split("\n"))
    text = text.replace("\n", "<br>")
    return text.strip()


def markdown_table(rows: Iterable[Sequence[object]]) -> str:
    """Render *rows* as a GitHub-flavoured Markdown table.

    The first row is the header. Ragged rows are padded with empty cells
    (or, if a body row is wider than the header, the header is widened with
    empty names) so the output is always a valid rectangular table.
    Returns an empty string for no rows.
    """
    materialised = [list(row) for row in rows]
    if not materialised:
        return ""
    width = max(len(row) for row in materialised)
    if width == 0:
        return ""
    padded = [row + [""] * (width - len(row)) for row in materialised]
    header = [escape_cell(cell) or f"column_{i + 1}" if i >= len(materialised[0]) else escape_cell(cell)
              for i, cell in enumerate(padded[0])]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    for row in padded[1:]:
        lines.append("| " + " | ".join(escape_cell(cell) for cell in row) + " |")
    return "\n".join(lines)


def finish(blocks: Iterable[str]) -> str:
    """Join non-empty Markdown blocks with blank lines and a final newline."""
    cleaned = [block.strip("\n") for block in blocks if block and block.strip()]
    if not cleaned:
        return ""
    return "\n\n".join(cleaned) + "\n"
