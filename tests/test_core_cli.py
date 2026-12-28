"""Tests for the public API dispatch and the CLI (main([...]) codes)."""

import io
import sys
from pathlib import Path

import pytest

from helpers import make_docx
from markforge import (
    SUPPORTED_FORMATS,
    ConversionError,
    UnsupportedFormatError,
    convert_bytes,
    convert_file,
    convert_text,
    list_formats,
)
from markforge.cli import main


def test_supported_formats() -> None:
    assert list_formats() == SUPPORTED_FORMATS
    assert set(SUPPORTED_FORMATS) == {
        "txt", "md", "csv", "tsv", "json", "html", "docx", "xlsx", "pptx"
    }


def test_unsupported_format_errors() -> None:
    with pytest.raises(UnsupportedFormatError):
        convert_bytes(b"%PDF-1.4", "pdf")
    with pytest.raises(UnsupportedFormatError):
        convert_text("hi", "exe")
    with pytest.raises(ConversionError):
        convert_text("not bytes", "docx")


def test_convert_file_dispatch_and_missing(tmp_path: Path) -> None:
    page = tmp_path / "page.html"
    page.write_text("<h1>Hi</h1>", encoding="utf-8")
    assert convert_file(page) == "# Hi\n"
    doc = tmp_path / "report.docx"
    doc.write_bytes(make_docx())
    assert "# Quarterly Report" in convert_file(str(doc))
    with pytest.raises(FileNotFoundError):
        convert_file(tmp_path / "missing.txt")


def test_cli_single_file_to_stdout_and_output(tmp_path: Path, capsys) -> None:
    source = tmp_path / "data.csv"
    source.write_text("a,b\n1,2\n", encoding="utf-8")
    assert main([str(source)]) == 0
    assert "| a | b |" in capsys.readouterr().out
    target = tmp_path / "data.md"
    assert main([str(source), "-o", str(target)]) == 0
    assert target.read_text(encoding="utf-8").startswith("| a | b |")


def test_cli_list_formats(capsys) -> None:
    assert main(["--list-formats"]) == 0
    printed = capsys.readouterr().out.split()
    assert printed == list(SUPPORTED_FORMATS)


def test_cli_stdin_mode(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("<h1>From stdin</h1>"))
    assert main(["-", "--format", "html"]) == 0
    assert capsys.readouterr().out == "# From stdin\n"


def test_cli_stdin_requires_format(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("hello"))
    assert main(["-"]) == 2
    assert "--format" in capsys.readouterr().err


def test_cli_errors_return_nonzero(tmp_path: Path, capsys) -> None:
    assert main([str(tmp_path / "missing.txt")]) == 1
    bad = tmp_path / "file.pdf"
    bad.write_bytes(b"%PDF")
    assert main([str(bad)]) == 1
    corrupt = tmp_path / "broken.docx"
    corrupt.write_bytes(b"nope")
    assert main([str(corrupt)]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_batch_mode_mirrors_tree(tmp_path: Path, capsys) -> None:
    source = tmp_path / "docs"
    (source / "nested").mkdir(parents=True)
    (source / "a.html").write_text("<h1>A</h1>", encoding="utf-8")
    (source / "nested" / "b.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    (source / "skip.bin").write_bytes(b"\x00\x01")
    destination = tmp_path / "out"
    assert main([str(source), "-o", str(destination)]) == 0
    assert (destination / "a.md").read_text(encoding="utf-8") == "# A\n"
    assert "| x | y |" in (destination / "nested" / "b.md").read_text(encoding="utf-8")
    assert not (destination / "skip.md").exists()
    assert "converted 2" in capsys.readouterr().err


def test_cli_batch_reports_failures_but_continues(tmp_path: Path) -> None:
    source = tmp_path / "docs"
    source.mkdir()
    (source / "good.txt").write_text("hello", encoding="utf-8")
    (source / "broken.docx").write_bytes(b"nope")
    destination = tmp_path / "out"
    assert main([str(source), "-o", str(destination)]) == 1
    assert (destination / "good.md").exists()
