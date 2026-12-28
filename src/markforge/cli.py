"""Command-line interface for markforge.

Examples:
    python -m markforge report.docx -o report.md
    python -m markforge page.html                  # Markdown to stdout
    cat page.html | python -m markforge - --format html
    python -m markforge ./docs -o ./docs-markdown  # recursive batch mode
    python -m markforge --list-formats
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import SUPPORTED_FORMATS, convert_bytes, convert_file, normalise_format
from .errors import MarkforgeError


def _parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="markforge",
        description="Convert documents (txt, md, csv, tsv, json, html, "
                    "docx, xlsx, pptx) to clean Markdown.",
    )
    parser.add_argument(
        "input", nargs="?",
        help="file to convert, a directory for recursive batch mode, "
             "or '-' to read stdin",
    )
    parser.add_argument(
        "-o", "--output",
        help="output .md file (single-file/stdin mode) or output "
             "directory (batch mode); defaults to stdout, or to "
             "'<input>_markdown' beside the input directory in batch mode",
    )
    parser.add_argument(
        "--format", dest="format",
        help="input format override, e.g. --format html (required for stdin)",
    )
    parser.add_argument(
        "--list-formats", action="store_true",
        help="list supported formats and exit",
    )
    parser.add_argument("--version", action="version", version=f"markforge {__version__}")
    return parser


def _read_stdin() -> bytes:
    """Read all of stdin as bytes, tolerating text-only test doubles."""
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        return buffer.read()
    data = sys.stdin.read()
    return data.encode("utf-8") if isinstance(data, str) else data


def _emit(markdown: str, output: str | None) -> None:
    """Write *markdown* to *output* file, or stdout when output is None."""
    if output:
        Path(output).write_text(markdown, encoding="utf-8")
    else:
        sys.stdout.write(markdown)


def _convert_batch(source: Path, output: str | None) -> int:
    """Recursively convert supported files under *source*, mirroring paths."""
    destination = Path(output) if output else source.with_name(source.name + "_markdown")
    converted = skipped = failed = 0
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        try:
            fmt = normalise_format(path.suffix)
        except MarkforgeError:
            skipped += 1
            continue
        target = destination / path.relative_to(source).with_suffix(".md")
        try:
            markdown = convert_bytes(path.read_bytes(), fmt)
        except (MarkforgeError, OSError) as exc:
            print(f"error: {path}: {exc}", file=sys.stderr)
            failed += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown, encoding="utf-8")
        converted += 1
    print(
        f"batch: converted {converted}, skipped {skipped} unsupported, "
        f"failed {failed} -> {destination}",
        file=sys.stderr,
    )
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; return a process exit code (0 = success)."""
    parser = _parser()
    args = parser.parse_args(argv)

    if args.list_formats:
        for fmt in SUPPORTED_FORMATS:
            print(fmt)
        return 0
    if not args.input:
        parser.print_usage(sys.stderr)
        print("error: an input file, directory or '-' is required", file=sys.stderr)
        return 2

    try:
        if args.input == "-":
            if not args.format:
                print("error: stdin mode requires --format, e.g. --format html",
                      file=sys.stderr)
                return 2
            _emit(convert_bytes(_read_stdin(), args.format), args.output)
            return 0

        source = Path(args.input)
        if not source.exists():
            print(f"error: no such file or directory: {source}", file=sys.stderr)
            return 1
        if source.is_dir():
            return _convert_batch(source, args.output)

        if args.format:
            markdown = convert_bytes(source.read_bytes(), args.format)
        else:
            markdown = convert_file(source)
        _emit(markdown, args.output)
        return 0
    except MarkforgeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
