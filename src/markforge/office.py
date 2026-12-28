"""Office Open XML converters (docx / xlsx / pptx) using zipfile + XML.

These formats are ZIP archives of XML parts, so a useful text/structure
extraction needs no third-party dependency. Fidelity is deliberately
honest: headings, paragraphs, lists, tables and emphasis are preserved;
page layout, fonts, images (beyond placeholders) and embedded objects
are not.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from xml.etree import ElementTree as ET

from .errors import ConversionError
from .tables import finish, markdown_table

_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def _q(prefix: str, local: str) -> str:
    """Return a Clark-notation qualified name for ElementTree."""
    return f"{{{_NS[prefix]}}}{local}"


def _open_zip(data: bytes, kind: str) -> zipfile.ZipFile:
    """Open *data* as a ZIP, raising ConversionError when it is not one."""
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ConversionError(f"not a valid {kind} file (not a ZIP archive): {exc}") from exc


def _read_xml(zf: zipfile.ZipFile, name: str, kind: str) -> ET.Element:
    """Read and parse one XML part, with a clear error when missing/bad."""
    try:
        raw = zf.read(name)
    except KeyError as exc:
        raise ConversionError(f"corrupt {kind} file: missing part {name!r}") from exc
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ConversionError(f"corrupt {kind} file: invalid XML in {name!r}: {exc}") from exc


def _read_xml_optional(zf: zipfile.ZipFile, name: str) -> ET.Element | None:
    """Parse an optional XML part; return None when absent or unreadable."""
    if name not in zf.namelist():
        return None
    try:
        return ET.fromstring(zf.read(name))
    except ET.ParseError:
        return None


def _relationships(zf: zipfile.ZipFile, part: str) -> dict[str, str]:
    """Map relationship id -> target for a part's ``.rels`` file."""
    directory, _, filename = part.rpartition("/")
    rels_name = f"{directory}/_rels/{filename}.rels" if directory else f"_rels/{filename}.rels"
    root = _read_xml_optional(zf, rels_name)
    if root is None:
        return {}
    result: dict[str, str] = {}
    for rel in root.findall(_q("rel", "Relationship")):
        rel_id, target = rel.get("Id"), rel.get("Target")
        if rel_id and target:
            result[rel_id] = target
    return result


def _resolve_target(base_part: str, target: str) -> str:
    """Resolve a relationship target relative to its owning part."""
    if target.startswith("/"):
        return target.lstrip("/")
    base_dir = posixpath.dirname(base_part)
    return posixpath.normpath(posixpath.join(base_dir, target))


def _wrap(text: str, marker: str) -> str:
    """Wrap stripped *text* in an emphasis *marker*."""
    stripped = text.strip()
    if not stripped:
        return text
    leading = " " if text[:1].isspace() else ""
    trailing = " " if text[-1:].isspace() else ""
    return f"{leading}{marker}{stripped}{marker}{trailing}"


def _emphasise(text: str, bold: bool, italic: bool) -> str:
    """Apply bold/italic Markdown markers to *text*."""
    if bold and italic:
        return _wrap(text, "***")
    if bold:
        return _wrap(text, "**")
    if italic:
        return _wrap(text, "*")
    return text


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def _docx_run_text(run: ET.Element) -> str:
    """Inline Markdown for one ``w:r`` run (bold/italic, tabs, breaks)."""
    props = run.find(_q("w", "rPr"))
    bold = italic = False
    if props is not None:
        for name in ("b", "i"):
            el = props.find(_q("w", name))
            if el is not None and el.get(_q("w", "val")) not in {"0", "false", "off"}:
                if name == "b":
                    bold = True
                else:
                    italic = True
    parts: list[str] = []
    for child in run:
        if child.tag == _q("w", "t"):
            parts.append(child.text or "")
        elif child.tag == _q("w", "tab"):
            parts.append("\t")
        elif child.tag in {_q("w", "br"), _q("w", "cr")}:
            parts.append("\n")
    return _emphasise("".join(parts), bold, italic)


def _docx_inline(element: ET.Element, rels: dict[str, str]) -> str:
    """Inline Markdown for a paragraph's runs and hyperlinks."""
    parts: list[str] = []
    for child in element:
        if child.tag == _q("w", "r"):
            parts.append(_docx_run_text(child))
        elif child.tag == _q("w", "hyperlink"):
            label = "".join(_docx_inline(node, rels) if node.tag != _q("w", "r")
                            else _docx_run_text(node) for node in child)
            rel_id = child.get(_q("r", "id"))
            target = rels.get(rel_id or "", "")
            label = label.strip()
            if target and label:
                parts.append(f"[{label}]({target})")
            else:
                parts.append(label)
        elif child.tag in {_q("w", "smartTag"), _q("w", "ins")}:
            parts.append(_docx_inline(child, rels))
    return "".join(parts)


def _docx_numbering(zf: zipfile.ZipFile) -> dict[tuple[str, str], bool]:
    """Map (numId, level) -> True when the list format is ordered."""
    root = _read_xml_optional(zf, "word/numbering.xml")
    if root is None:
        return {}
    abstract: dict[str, dict[str, bool]] = {}
    for abs_num in root.findall(_q("w", "abstractNum")):
        abs_id = abs_num.get(_q("w", "abstractNumId")) or ""
        levels: dict[str, bool] = {}
        for lvl in abs_num.findall(_q("w", "lvl")):
            fmt_el = lvl.find(_q("w", "numFmt"))
            fmt = fmt_el.get(_q("w", "val")) if fmt_el is not None else ""
            levels[lvl.get(_q("w", "ilvl")) or "0"] = fmt not in {"bullet", "none", ""}
        abstract[abs_id] = levels
    result: dict[tuple[str, str], bool] = {}
    for num in root.findall(_q("w", "num")):
        num_id = num.get(_q("w", "numId")) or ""
        abs_el = num.find(_q("w", "abstractNumId"))
        abs_id = abs_el.get(_q("w", "val")) if abs_el is not None else ""
        for level, ordered in abstract.get(abs_id or "", {}).items():
            result[(num_id, level)] = ordered
    return result


def _docx_paragraph(
    para: ET.Element,
    rels: dict[str, str],
    numbering: dict[tuple[str, str], bool],
    counters: dict[tuple[str, str], int],
) -> str:
    """Render one ``w:p`` as a heading, list item or plain paragraph."""
    text = _docx_inline(para, rels).strip()
    if not text:
        return ""
    props = para.find(_q("w", "pPr"))
    style = ""
    level: int | None = None
    num_id = ""
    if props is not None:
        style_el = props.find(_q("w", "pStyle"))
        if style_el is not None:
            style = style_el.get(_q("w", "val")) or ""
        num_pr = props.find(_q("w", "numPr"))
        if num_pr is not None:
            ilvl = num_pr.find(_q("w", "ilvl"))
            num = num_pr.find(_q("w", "numId"))
            level = int(ilvl.get(_q("w", "val")) or 0) if ilvl is not None else 0
            num_id = (num.get(_q("w", "val")) or "") if num is not None else ""
    heading = re.fullmatch(r"(?:Heading|heading)\s*([1-6])", style)
    if heading:
        return "#" * int(heading.group(1)) + " " + text
    if style.lower() in {"title"}:
        return "# " + text
    if level is not None:
        indent = "  " * level
        if numbering.get((num_id, str(level)), False):
            key = (num_id, str(level))
            counters[key] = counters.get(key, 0) + 1
            return f"{indent}{counters[key]}. {text}"
        return f"{indent}- {text}"
    return text


def _docx_table(table: ET.Element, rels: dict[str, str]) -> str:
    """Render a ``w:tbl`` as a Markdown table (first row = header)."""
    rows: list[list[str]] = []
    for row in table.findall(_q("w", "tr")):
        cells: list[str] = []
        for cell in row.findall(_q("w", "tc")):
            paragraphs = [
                _docx_inline(p, rels).strip()
                for p in cell.findall(_q("w", "p"))
            ]
            cells.append(" ".join(p for p in paragraphs if p))
        if cells:
            rows.append(cells)
    return markdown_table(rows) if rows else ""


def convert_docx(data: bytes) -> str:
    """Convert DOCX bytes to Markdown (headings, lists, tables, links)."""
    with _open_zip(data, "docx") as zf:
        document = _read_xml(zf, "word/document.xml", "docx")
        rels = _relationships(zf, "word/document.xml")
        numbering = _docx_numbering(zf)
    body = document.find(_q("w", "body"))
    if body is None:
        raise ConversionError("corrupt docx file: no document body")
    blocks: list[str] = []
    list_buffer: list[str] = []
    counters: dict[tuple[str, str], int] = {}

    def flush_list() -> None:
        if list_buffer:
            blocks.append("\n".join(list_buffer))
            list_buffer.clear()
            counters.clear()

    for child in body:
        if child.tag == _q("w", "p"):
            rendered = _docx_paragraph(child, rels, numbering, counters)
            if rendered.lstrip().startswith(("- ",)) or re.match(r"\s*\d+\. ", rendered):
                list_buffer.append(rendered)
            else:
                flush_list()
                if rendered:
                    blocks.append(rendered)
        elif child.tag == _q("w", "tbl"):
            flush_list()
            rendered = _docx_table(child, rels)
            if rendered:
                blocks.append(rendered)
    flush_list()
    return finish(blocks)


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------

def _column_index(reference: str) -> int:
    """Zero-based column index from a cell reference like ``BC12``."""
    letters = re.match(r"[A-Z]+", reference.upper())
    if not letters:
        return 0
    index = 0
    for char in letters.group(0):
        index = index * 26 + (ord(char) - ord("A") + 1)
    return index - 1


def _shared_strings(zf: zipfile.ZipFile) -> list[str]:
    """All shared strings (rich-text runs concatenated)."""
    root = _read_xml_optional(zf, "xl/sharedStrings.xml")
    if root is None:
        return []
    strings: list[str] = []
    for item in root.findall(_q("s", "si")):
        strings.append("".join(t.text or "" for t in item.iter(_q("s", "t"))))
    return strings


def _format_number(raw: str) -> str:
    """Normalise a numeric cell value (``42.0`` -> ``42``)."""
    try:
        value = float(raw)
    except ValueError:
        return raw
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return repr(value)


def _xlsx_sheet_rows(sheet: ET.Element, shared: list[str]) -> list[list[str]]:
    """Extract a worksheet as a rectangular grid of strings."""
    rows: list[list[str]] = []
    for row_el in sheet.iter(_q("s", "row")):
        cells: dict[int, str] = {}
        next_col = 0
        for cell in row_el.findall(_q("s", "c")):
            ref = cell.get("r") or ""
            col = _column_index(ref) if ref else next_col
            next_col = col + 1
            cell_type = cell.get("t") or "n"
            value_el = cell.find(_q("s", "v"))
            raw = value_el.text if value_el is not None else None
            if cell_type == "s" and raw is not None:
                try:
                    value = shared[int(raw)]
                except (ValueError, IndexError):
                    value = ""
            elif cell_type == "inlineStr":
                inline = cell.find(_q("s", "is"))
                value = "".join(t.text or "" for t in inline.iter(_q("s", "t"))) if inline is not None else ""
            elif cell_type == "b":
                value = "TRUE" if raw in {"1", "true"} else "FALSE"
            elif raw is None:
                value = ""
            elif cell_type in {"str", "e"}:
                value = raw
            else:
                value = _format_number(raw)
            cells[col] = value
        if cells:
            width = max(cells) + 1
            rows.append([cells.get(i, "") for i in range(width)])
        else:
            rows.append([])
    while rows and not any(cell.strip() for cell in rows[-1]):
        rows.pop()
    return [row for row in rows if any(cell.strip() for cell in row)]


def convert_xlsx(data: bytes) -> str:
    """Convert XLSX bytes to Markdown: one heading + table per sheet."""
    with _open_zip(data, "xlsx") as zf:
        shared = _shared_strings(zf)
        workbook = _read_xml_optional(zf, "xl/workbook.xml")
        sheets: list[tuple[str, str]] = []
        if workbook is not None:
            rels = _relationships(zf, "xl/workbook.xml")
            for sheet in workbook.iter(_q("s", "sheet")):
                name = sheet.get("name") or "Sheet"
                rel_id = sheet.get(_q("r", "id")) or ""
                target = rels.get(rel_id, "")
                if target:
                    sheets.append((name, _resolve_target("xl/workbook.xml", target)))
        if not sheets:
            names = sorted(
                (n for n in zf.namelist()
                 if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                key=lambda n: int(re.search(r"(\d+)", n).group(1)),  # type: ignore[union-attr]
            )
            sheets = [(f"Sheet{i + 1}", name) for i, name in enumerate(names)]
        if not sheets:
            raise ConversionError("corrupt xlsx file: no worksheets found")
        blocks: list[str] = []
        for name, part in sheets:
            sheet = _read_xml(zf, part, "xlsx")
            rows = _xlsx_sheet_rows(sheet, shared)
            blocks.append(f"## {name}")
            blocks.append(markdown_table(rows) if rows else "_Empty sheet._")
    return finish(blocks)


# ---------------------------------------------------------------------------
# PPTX
# ---------------------------------------------------------------------------

def _pptx_paragraph_text(para: ET.Element) -> str:
    """Inline Markdown for one ``a:p`` paragraph (bold/italic runs)."""
    parts: list[str] = []
    for child in para:
        if child.tag == _q("a", "r"):
            props = child.find(_q("a", "rPr"))
            bold = props is not None and props.get("b") in {"1", "true"}
            italic = props is not None and props.get("i") in {"1", "true"}
            text_el = child.find(_q("a", "t"))
            parts.append(_emphasise(text_el.text or "" if text_el is not None else "", bold, italic))
        elif child.tag == _q("a", "fld"):
            text_el = child.find(_q("a", "t"))
            if text_el is not None:
                parts.append(text_el.text or "")
        elif child.tag == _q("a", "br"):
            parts.append(" ")
    return "".join(parts).strip()


def _pptx_table(table: ET.Element) -> str:
    """Render an ``a:tbl`` graphic-frame table as Markdown."""
    rows: list[list[str]] = []
    for row in table.findall(_q("a", "tr")):
        cells: list[str] = []
        for cell in row.findall(_q("a", "tc")):
            texts = [_pptx_paragraph_text(p) for p in cell.iter(_q("a", "p"))]
            cells.append(" ".join(t for t in texts if t))
        if cells:
            rows.append(cells)
    return markdown_table(rows) if rows else ""


def _slide_sort_key(name: str) -> int:
    """Numeric slide order from ``ppt/slides/slideN.xml``."""
    match = re.search(r"slide(\d+)\.xml$", name)
    return int(match.group(1)) if match else 0


def convert_pptx(data: bytes) -> str:
    """Convert PPTX bytes to Markdown: a heading and bullets per slide."""
    with _open_zip(data, "pptx") as zf:
        slide_names = sorted(
            (n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
            key=_slide_sort_key,
        )
        if not slide_names:
            raise ConversionError("corrupt pptx file: no slides found")
        blocks: list[str] = []
        for number, name in enumerate(slide_names, start=1):
            slide = _read_xml(zf, name, "pptx")
            title = ""
            lines: list[str] = []
            tables: list[str] = []
            for shape in slide.iter(_q("p", "sp")):
                placeholder = shape.find(f".//{_q('p', 'ph')}")
                ph_type = placeholder.get("type") if placeholder is not None else None
                tx_body = shape.find(_q("p", "txBody"))
                if tx_body is None:
                    continue
                paragraphs = tx_body.findall(_q("a", "p"))
                if ph_type in {"title", "ctrTitle"} and not title:
                    title = " ".join(
                        t for t in (_pptx_paragraph_text(p) for p in paragraphs) if t
                    )
                    continue
                for para in paragraphs:
                    text = _pptx_paragraph_text(para)
                    if not text:
                        continue
                    props = para.find(_q("a", "pPr"))
                    level = int(props.get("lvl") or 0) if props is not None else 0
                    no_bullet = props is not None and props.find(_q("a", "buNone")) is not None
                    if no_bullet:
                        lines.append(text)
                    else:
                        lines.append(f"{'  ' * level}- {text}")
            for table in slide.iter(_q("a", "tbl")):
                rendered = _pptx_table(table)
                if rendered:
                    tables.append(rendered)
            heading = f"## Slide {number}" + (f" — {title}" if title else "")
            blocks.append(heading)
            if lines:
                blocks.append("\n".join(lines))
            blocks.extend(tables)
            if not lines and not tables:
                blocks.append("_No text on this slide._")
    return finish(blocks)
