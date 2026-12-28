"""Public conversion API: dispatch by format to the right converter."""

from __future__ import annotations

from pathlib import Path

from . import html_format, office, text_formats
from .errors import ConversionError, UnsupportedFormatError

#: Canonical format names supported by markforge.
SUPPORTED_FORMATS: tuple[str, ...] = (
    "txt", "md", "csv", "tsv", "json", "html", "docx", "xlsx", "pptx",
)

_ALIASES = {
    "text": "txt",
    "markdown": "md",
    "htm": "html",
    "xhtml": "html",
}

_BINARY_FORMATS = {"docx", "xlsx", "pptx"}


def normalise_format(format_name: str) -> str:
    """Normalise a suffix/format name (``.HTML`` -> ``html``).

    Raises:
        UnsupportedFormatError: if the format is not supported.
    """
    name = format_name.strip().lower().lstrip(".")
    name = _ALIASES.get(name, name)
    if name not in SUPPORTED_FORMATS:
        raise UnsupportedFormatError(format_name, SUPPORTED_FORMATS)
    return name


def list_formats() -> tuple[str, ...]:
    """Return the supported format names, e.g. ``("txt", "md", ...)``."""
    return SUPPORTED_FORMATS


def convert_text(text: str, format: str = "txt") -> str:
    """Convert *text* in the given *format* to Markdown.

    Only text formats (txt, md, csv, tsv, json, html) make sense here;
    binary Office formats raise :class:`ConversionError` pointing at
    :func:`convert_bytes` / :func:`convert_file`.
    """
    fmt = normalise_format(format)
    if fmt in _BINARY_FORMATS:
        raise ConversionError(
            f"{fmt} is a binary format; use convert_bytes() or convert_file()"
        )
    converters = {
        "txt": text_formats.convert_txt,
        "md": text_formats.convert_md,
        "csv": text_formats.convert_csv,
        "tsv": text_formats.convert_tsv,
        "json": text_formats.convert_json,
        "html": html_format.convert_html,
    }
    return converters[fmt](text)


def convert_bytes(data: bytes, suffix: str) -> str:
    """Convert raw *data* identified by *suffix* (``"html"``, ``".docx"``...).

    Text formats are decoded as UTF-8 (with BOM tolerance), falling back
    to Latin-1 so legacy files still convert instead of crashing.
    """
    fmt = normalise_format(suffix)
    if fmt == "docx":
        return office.convert_docx(data)
    if fmt == "xlsx":
        return office.convert_xlsx(data)
    if fmt == "pptx":
        return office.convert_pptx(data)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return convert_text(text, fmt)


def convert_file(path: str | Path) -> str:
    """Convert the file at *path* to Markdown, dispatching on its suffix.

    Raises:
        FileNotFoundError: if *path* does not exist.
        IsADirectoryError: if *path* is a directory (use the CLI batch mode).
        UnsupportedFormatError: for unknown suffixes.
        ConversionError: for corrupt input.
    """
    file_path = Path(path)
    fmt = normalise_format(file_path.suffix)
    data = file_path.read_bytes()
    return convert_bytes(data, fmt)
