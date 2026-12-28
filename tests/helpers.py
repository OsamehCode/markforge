"""Programmatic minimal Office fixtures (zipfile + XML strings, no network)."""

from __future__ import annotations

import io
import zipfile

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _zip(parts: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in parts.items():
            zf.writestr(name, content)
    return buffer.getvalue()


def make_docx() -> bytes:
    """A docx with a heading, bold/italic, a hyperlink, lists and a table."""
    document = f"""<?xml version="1.0"?>
<w:document {W} {R}><w:body>
  <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
    <w:r><w:t>Quarterly Report</w:t></w:r></w:p>
  <w:p><w:r><w:t xml:space="preserve">Revenue grew </w:t></w:r>
    <w:r><w:rPr><w:b/></w:rPr><w:t>strongly</w:t></w:r>
    <w:r><w:t xml:space="preserve"> this </w:t></w:r>
    <w:r><w:rPr><w:i/></w:rPr><w:t>quarter</w:t></w:r>
    <w:r><w:t>.</w:t></w:r></w:p>
  <w:p><w:r><w:t xml:space="preserve">See </w:t></w:r>
    <w:hyperlink r:id="rId5"><w:r><w:t>the dashboard</w:t></w:r></w:hyperlink>
    <w:r><w:t>.</w:t></w:r></w:p>
  <w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>
    <w:r><w:t>First point</w:t></w:r></w:p>
  <w:p><w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr></w:pPr>
    <w:r><w:t>Nested point</w:t></w:r></w:p>
  <w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr></w:pPr>
    <w:r><w:t>Step one</w:t></w:r></w:p>
  <w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr></w:pPr>
    <w:r><w:t>Step two</w:t></w:r></w:p>
  <w:tbl>
    <w:tr><w:tc><w:p><w:r><w:t>Region</w:t></w:r></w:p></w:tc>
          <w:tc><w:p><w:r><w:t>Sales</w:t></w:r></w:p></w:tc></w:tr>
    <w:tr><w:tc><w:p><w:r><w:t>North | South</w:t></w:r></w:p></w:tc>
          <w:tc><w:p><w:r><w:t>42</w:t></w:r></w:p></w:tc></w:tr>
  </w:tbl>
</w:body></w:document>"""
    numbering = f"""<?xml version="1.0"?>
<w:numbering {W}>
  <w:abstractNum w:abstractNumId="0">
    <w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/></w:lvl>
    <w:lvl w:ilvl="1"><w:numFmt w:val="bullet"/></w:lvl>
  </w:abstractNum>
  <w:abstractNum w:abstractNumId="1">
    <w:lvl w:ilvl="0"><w:numFmt w:val="decimal"/></w:lvl>
  </w:abstractNum>
  <w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>
  <w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>
</w:numbering>"""
    rels = """<?xml version="1.0"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
    Target="https://example.com/dashboard" TargetMode="External"/>
</Relationships>"""
    return _zip({
        "word/document.xml": document,
        "word/numbering.xml": numbering,
        "word/_rels/document.xml.rels": rels,
    })


def make_xlsx() -> bytes:
    """An xlsx with two sheets: shared strings, inline string, sparse cell."""
    workbook = f"""<?xml version="1.0"?>
<workbook {S} {R}><sheets>
  <sheet name="People" sheetId="1" r:id="rId1"/>
  <sheet name="Notes" sheetId="2" r:id="rId2"/>
</sheets></workbook>"""
    rels = """<?xml version="1.0"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="x" Target="worksheets/sheet2.xml"/>
</Relationships>"""
    shared = f"""<?xml version="1.0"?>
<sst {S} count="4" uniqueCount="4">
  <si><t>name</t></si><si><t>score</t></si><si><t>Ada</t></si>
  <si><r><t>Gra</t></r><r><t>ce</t></r></si>
</sst>"""
    sheet1 = f"""<?xml version="1.0"?>
<worksheet {S}><sheetData>
  <row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>
             <c r="C1" t="inlineStr"><is><t>active</t></is></c></row>
  <row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>9.5</v></c>
             <c r="C2" t="b"><v>1</v></c></row>
  <row r="3"><c r="A3" t="s"><v>3</v></c><c r="C3" t="b"><v>0</v></c></row>
</sheetData></worksheet>"""
    sheet2 = f"""<?xml version="1.0"?>
<worksheet {S}><sheetData>
  <row r="1"><c r="A1" t="inlineStr"><is><t>note</t></is></c></row>
  <row r="2"><c r="A2" t="str"><v>hello | world</v></c></row>
</sheetData></worksheet>"""
    return _zip({
        "xl/workbook.xml": workbook,
        "xl/_rels/workbook.xml.rels": rels,
        "xl/sharedStrings.xml": shared,
        "xl/worksheets/sheet1.xml": sheet1,
        "xl/worksheets/sheet2.xml": sheet2,
    })


def _slide(title: str, bullets: list[tuple[int, str]]) -> str:
    items = "".join(
        f'<a:p><a:pPr lvl="{lvl}"/><a:r><a:t>{text}</a:t></a:r></a:p>'
        for lvl, text in bullets
    )
    return f"""<?xml version="1.0"?>
<p:sld {P} {A}><p:cSld><p:spTree>
  <p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>
    <p:txBody><a:p><a:r><a:t>{title}</a:t></a:r></a:p></p:txBody></p:sp>
  <p:sp><p:txBody>{items}</p:txBody></p:sp>
</p:spTree></p:cSld></p:sld>"""


def make_pptx() -> bytes:
    """A pptx with two slides, nested bullets and a table on slide 2."""
    slide2 = f"""<?xml version="1.0"?>
<p:sld {P} {A}><p:cSld><p:spTree>
  <p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>
    <p:txBody><a:p><a:r><a:t>Results</a:t></a:r></a:p></p:txBody></p:sp>
  <p:graphicFrame><a:graphic><a:graphicData><a:tbl>
    <a:tr><a:tc><a:txBody><a:p><a:r><a:t>Metric</a:t></a:r></a:p></a:txBody></a:tc>
          <a:tc><a:txBody><a:p><a:r><a:t>Value</a:t></a:r></a:p></a:txBody></a:tc></a:tr>
    <a:tr><a:tc><a:txBody><a:p><a:r><a:t>Accuracy</a:t></a:r></a:p></a:txBody></a:tc>
          <a:tc><a:txBody><a:p><a:r><a:t>0.95</a:t></a:r></a:p></a:txBody></a:tc></a:tr>
  </a:tbl></a:graphicData></a:graphic></p:graphicFrame>
</p:spTree></p:cSld></p:sld>"""
    return _zip({
        "ppt/slides/slide1.xml": _slide(
            "Introduction", [(0, "Why Markdown"), (1, "Clean for LLMs"), (0, "Roadmap")]
        ),
        "ppt/slides/slide2.xml": slide2,
        "ppt/slides/slide10.xml": _slide("Appendix", [(0, "Extra detail")]),
    })
