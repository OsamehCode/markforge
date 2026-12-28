"""Converters for plain-text formats: txt, md, csv, tsv and json."""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any

from .errors import ConversionError
from .tables import finish, markdown_table

_LIST_LINE = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+\S")


def _normalise_newlines(text: str) -> str:
    """Return *text* with LF newlines and no BOM / trailing spaces."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.split("\n"))


def convert_txt(text: str) -> str:
    """Convert plain text to Markdown with paragraph detection.

    Blank lines separate paragraphs; hard-wrapped lines inside a paragraph
    are joined with a space. Blocks that are entirely list-like lines keep
    their line breaks so lists survive.
    """
    text = _normalise_newlines(text)
    blocks: list[str] = []
    for block in re.split(r"\n[ \t]*\n", text):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if len(lines) > 1 and all(_LIST_LINE.match(line) for line in lines):
            blocks.append("\n".join(lines))
        else:
            blocks.append(" ".join(lines))
    return finish(blocks)


def convert_md(text: str) -> str:
    """Normalise Markdown: LF newlines, no trailing space, tidy blank runs."""
    text = _normalise_newlines(text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip("\n")
    return text + "\n" if text.strip() else ""


def convert_delimited(text: str, delimiter: str) -> str:
    """Convert CSV/TSV *text* to a Markdown table (first row = header)."""
    text = text.lstrip("\ufeff")
    if not text.strip():
        return ""
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error as exc:  # pragma: no cover - csv is very permissive
        raise ConversionError(f"could not parse delimited text: {exc}") from exc
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        return ""
    return finish([markdown_table(rows)])


def convert_csv(text: str) -> str:
    """Convert CSV text to a Markdown table."""
    return convert_delimited(text, ",")


def convert_tsv(text: str) -> str:
    """Convert TSV text to a Markdown table."""
    return convert_delimited(text, "\t")


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------

def _scalar(value: Any) -> str:
    """Render a JSON scalar as inline Markdown text."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _code_block(value: Any) -> str:
    """Render *value* as a fenced JSON code block (the fallback shape)."""
    return "```json\n" + json.dumps(value, indent=2, ensure_ascii=False) + "\n```"


def _is_table_shaped(value: Any) -> bool:
    """True for a non-empty list whose items are all flat-ish objects."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, dict) for item in value)
    )


def _table_from_objects(items: list[dict[str, Any]]) -> str:
    """Render a list of objects as a table; nested values become JSON text."""
    keys: list[str] = []
    for item in items:
        for key in item:
            if key not in keys:
                keys.append(key)
    rows: list[list[str]] = [keys]
    for item in items:
        row = []
        for key in keys:
            value = item.get(key, "")
            if isinstance(value, (dict, list)):
                row.append(json.dumps(value, ensure_ascii=False))
            else:
                row.append(_scalar(value) if value != "" else "")
        rows.append(row)
    return markdown_table(rows)


def _render_json(value: Any, level: int) -> list[str]:
    """Render a parsed JSON value as Markdown blocks at heading *level*."""
    if isinstance(value, dict):
        if not value:
            return ["_Empty object._"]
        blocks: list[str] = []
        for key, item in value.items():
            heading = "#" * min(level, 6) + f" {key}"
            if isinstance(item, dict):
                blocks.append(heading)
                blocks.extend(_render_json(item, level + 1))
            elif _is_table_shaped(item):
                blocks.append(heading)
                blocks.append(_table_from_objects(item))
            elif isinstance(item, list):
                blocks.append(heading)
                blocks.extend(_render_json(item, level + 1))
            else:
                blocks.append(f"**{key}:** {_scalar(item)}")
        return blocks
    if isinstance(value, list):
        if not value:
            return ["_Empty list._"]
        if _is_table_shaped(value):
            return [_table_from_objects(value)]
        if all(not isinstance(item, (dict, list)) for item in value):
            return ["\n".join(f"- {_scalar(item)}" for item in value)]
        # Mixed / deeply nested lists have no clean Markdown shape.
        return [_code_block(value)]
    return [_scalar(value)]


def convert_json(text: str) -> str:
    """Convert JSON text to structured Markdown.

    Objects become headings, arrays of objects become tables, arrays of
    scalars become bullet lists, and anything without a clean Markdown
    shape falls back to a fenced ``json`` code block.
    """
    try:
        value = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as exc:
        raise ConversionError(f"invalid JSON: {exc}") from exc
    if isinstance(value, (dict, list)):
        return finish(_render_json(value, level=2))
    return finish([_code_block(value)])
