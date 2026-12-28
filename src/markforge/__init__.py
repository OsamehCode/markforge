"""markforge — lightweight document-to-Markdown conversion, stdlib-first.

Convert txt, md, csv, tsv, json, html, docx, xlsx and pptx documents to
clean Markdown for LLM / RAG ingestion, with zero required dependencies.

Example:
    >>> from markforge import convert_text
    >>> print(convert_text("name,role\\nAda,engineer", "csv"))
    | name | role |
    | --- | --- |
    | Ada | engineer |
    <BLANKLINE>
"""

from .core import (
    SUPPORTED_FORMATS,
    convert_bytes,
    convert_file,
    convert_text,
    list_formats,
    normalise_format,
)
from .errors import ConversionError, MarkforgeError, UnsupportedFormatError

__version__ = "0.1.0"

__all__ = [
    "SUPPORTED_FORMATS",
    "ConversionError",
    "MarkforgeError",
    "UnsupportedFormatError",
    "__version__",
    "convert_bytes",
    "convert_file",
    "convert_text",
    "list_formats",
    "normalise_format",
]
