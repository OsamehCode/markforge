"""Tests for docx / xlsx / pptx conversion with generated fixtures."""

import pytest

from helpers import make_docx, make_pptx, make_xlsx
from markforge import ConversionError, convert_bytes


def test_docx_headings_emphasis_and_hyperlink() -> None:
    out = convert_bytes(make_docx(), "docx")
    assert "# Quarterly Report" in out
    assert "Revenue grew **strongly** this *quarter*." in out
    assert "[the dashboard](https://example.com/dashboard)" in out


def test_docx_bullet_and_numbered_lists() -> None:
    out = convert_bytes(make_docx(), ".docx")
    assert "- First point" in out
    assert "  - Nested point" in out
    assert "1. Step one" in out
    assert "2. Step two" in out


def test_docx_table_with_escaping() -> None:
    out = convert_bytes(make_docx(), "docx")
    assert "| Region | Sales |" in out
    assert r"| North \| South | 42 |" in out


def test_xlsx_sheets_shared_and_inline_strings() -> None:
    out = convert_bytes(make_xlsx(), "xlsx")
    assert "## People" in out
    assert "| name | score | active |" in out
    assert "| Ada | 9.5 | TRUE |" in out
    assert "| Grace |  | FALSE |" in out  # rich shared string + sparse cell
    assert "## Notes" in out
    assert r"hello \| world" in out


def test_pptx_slides_in_numeric_order_with_bullet_levels() -> None:
    out = convert_bytes(make_pptx(), "pptx")
    assert "## Slide 1 — Introduction" in out
    assert "- Why Markdown" in out
    assert "  - Clean for LLMs" in out
    assert out.index("Introduction") < out.index("Results") < out.index("Appendix")
    assert "## Slide 3 — Appendix" in out


def test_pptx_table() -> None:
    out = convert_bytes(make_pptx(), "pptx")
    assert "| Metric | Value |" in out
    assert "| Accuracy | 0.95 |" in out


@pytest.mark.parametrize("fmt", ["docx", "xlsx", "pptx"])
def test_corrupt_office_bytes_raise_conversion_error(fmt: str) -> None:
    with pytest.raises(ConversionError):
        convert_bytes(b"this is not a zip archive", fmt)
