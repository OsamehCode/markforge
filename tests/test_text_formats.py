"""Tests for txt / md / csv / tsv / json conversion."""

import pytest

from markforge import ConversionError, convert_bytes, convert_text


def test_txt_paragraph_detection_joins_wrapped_lines() -> None:
    text = "First line\nwrapped here.\n\nSecond paragraph\n\n\nThird."
    assert convert_text(text, "txt") == (
        "First line wrapped here.\n\nSecond paragraph\n\nThird.\n"
    )


def test_txt_list_block_keeps_line_breaks() -> None:
    assert convert_text("- one\n- two\n\nDone.", "txt") == "- one\n- two\n\nDone.\n"


def test_txt_empty() -> None:
    assert convert_text("  \n\n", "txt") == ""


def test_md_normalises_without_rewriting() -> None:
    assert convert_text("# Title  \r\n\r\n\r\n\r\nBody  \r\n", "md") == "# Title\n\nBody\n"


def test_csv_becomes_table_with_escaping() -> None:
    out = convert_text('name,note\nAda,"a | b"\nGrace,"line1\nline2"\n', "csv")
    assert "| name | note |" in out
    assert r"| Ada | a \| b |" in out
    assert "line1<br>line2" in out


def test_csv_ragged_rows_are_padded() -> None:
    out = convert_text("a,b,c\n1,2\n3,4,5,6\n", "csv")
    assert "| 1 | 2 |  |  |" in out
    assert "column_4" in out  # header widened for the longer body row


def test_tsv_becomes_table() -> None:
    out = convert_text("a\tb\n1\t2\n", "tsv")
    assert out == "| a | b |\n| --- | --- |\n| 1 | 2 |\n"


def test_csv_bom_and_empty() -> None:
    assert convert_bytes(b"\xef\xbb\xbfa,b\n1,2\n", ".csv").startswith("| a | b |")
    assert convert_text("", "csv") == ""


def test_json_object_headings_and_scalars() -> None:
    out = convert_text('{"title": "Report", "meta": {"pages": 3}}', "json")
    assert "**title:** Report" in out
    assert "## meta" in out
    assert "**pages:** 3" in out


def test_json_array_of_objects_becomes_table() -> None:
    out = convert_text('[{"name": "Ada", "score": 9}, {"name": "Grace", "extra": true}]', "json")
    assert "| name | score | extra |" in out
    assert "| Ada | 9 |  |" in out
    assert "| Grace |  | true |" in out


def test_json_nested_array_table_and_scalar_list() -> None:
    out = convert_text('{"tags": ["ai", "rag"], "rows": [{"a": 1}]}', "json")
    assert "## tags" in out and "- ai" in out and "- rag" in out
    assert "## rows" in out and "| a |" in out


def test_json_mixed_list_falls_back_to_code_block() -> None:
    out = convert_text('{"items": [{"a": 1}, "plain"]}', "json")
    assert "```json" in out


def test_json_scalar_and_invalid() -> None:
    assert "```json" in convert_text("42", "json")
    with pytest.raises(ConversionError):
        convert_text("{not json", "json")
