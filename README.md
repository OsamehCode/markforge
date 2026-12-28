<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:000000,100:1a1a1a&height=180&section=header&text=markforge&fontSize=48&fontColor=ffffff&animation=fadeIn" alt="markforge" width="100%" />

<a href="https://readme-typing-svg.demolab.com">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=18&pause=1000&color=D4D4D4&center=true&vCenter=true&width=700&lines=Documents+to+clean+Markdown;DOCX+%2B+XLSX+%2B+PPTX+%2B+HTML+%2B+CSV+%2B+JSON;Stdlib-first%2C+zero+required+dependencies;Built+for+LLM+and+RAG+ingestion" alt="Documents to clean Markdown" />
</a>

<br/>

<img src="https://img.shields.io/badge/Python-3.11%2B-000000?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
<img src="https://img.shields.io/badge/License-MIT-1a1a1a?style=for-the-badge" alt="MIT License" />
<img src="https://img.shields.io/badge/Status-Early%20development-333333?style=for-the-badge" alt="Status: early development" />
<img src="https://img.shields.io/badge/Dependencies-Zero%20required-000000?style=for-the-badge" alt="Dependencies: zero required" />

</div>

---

## Overview

**markforge** is a lightweight document-to-Markdown converter. It turns the files people actually have — Word documents, spreadsheets, slide decks, HTML pages, CSV exports, JSON payloads, plain text — into clean, structured Markdown that an LLM or a RAG pipeline can chunk, embed and cite.

It is **stdlib-first with zero required dependencies**: Office formats (`.docx`, `.xlsx`, `.pptx`) are ZIP archives of XML, so markforge reads them with `zipfile` + `xml.etree`; HTML is parsed with `html.parser`. Nothing to install beyond Python 3.11+, no network calls, no API keys.

It is in **early development**. Text and structure extraction work and are covered by tests; layout-perfect conversion is explicitly not the goal (see [Limitations](#limitations)).

## Why Markdown for LLM / RAG ingestion?

- **Structure survives.** Headings, lists and tables stay headings, lists and tables — so chunkers can split on section boundaries and models can read rows as rows, instead of flattened plain text.
- **Token-efficient.** Markdown carries that structure with far less markup noise than raw HTML or Office XML.
- **Inspectable.** When a retrieval result looks wrong, you can open the `.md` file and see exactly what the model was fed.

## Supported formats

| Format | What is preserved | Fidelity notes |
| --- | --- | --- |
| `.txt` | Paragraphs, list-like blocks | Blank lines separate paragraphs; hard-wrapped lines are joined |
| `.md` | Everything (normalised) | LF newlines, trailing space and excess blank lines tidied |
| `.csv` / `.tsv` | Markdown table | First row is the header; pipes/newlines in cells are escaped; ragged rows padded |
| `.json` | Headings, tables, bullet lists | Objects → headings, arrays of objects → tables, scalar arrays → lists; mixed/deeply nested shapes fall back to a fenced `json` code block |
| `.html` / `.htm` | Headings, paragraphs, lists, links, images (alt + src), tables, `pre`/`code`, blockquotes | `script`, `style`, `nav` and other page chrome stripped; no CSS/layout interpretation |
| `.docx` | Heading styles, bold/italic runs, bullet/numbered lists (with levels), tables, hyperlinks | Text/structure only: no images, headers/footers, footnotes or tracked-change rendering |
| `.xlsx` | One `## Sheet` heading + table per sheet; shared/inline strings, numbers, booleans, sparse cells | Cell values only: formulas are read as their cached values, dates/number formats are not applied, merged cells are not expanded |
| `.pptx` | `## Slide N — Title` per slide, bullet text with levels, tables | Speaker notes, images, charts and SmartArt are not extracted |

## Quickstart

From a local checkout of this repository:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
```

Convert a file, or a whole directory tree:

```bash
python -m markforge report.docx -o report.md
python -m markforge page.html                      # Markdown to stdout
cat page.html | python -m markforge - --format html
python -m markforge ./docs -o ./docs-markdown      # recursive batch mode
python -m markforge --list-formats
markforge --help                                   # console script (after install)
```

Batch mode walks the input directory recursively, mirrors the folder structure, writes a `.md` file per supported document, skips unsupported files, and reports `converted / skipped / failed` counts. Without `-o`, output goes to a sibling `<input>_markdown` directory.

Real output from converting an HTML page:

```markdown
# Release Notes

Version **0.1** ships [docs](https://example.com).

| Format | Status |
| --- | --- |
| docx | supported |
```

## Demo

```bash
python examples/demo.py
```

Real output:

```text
===== html -> markdown =====
# Product Notes

Markforge turns **documents** into clean Markdown.

- Zero required dependencies
- Ready for RAG pipelines

===== csv -> markdown =====
| name | role | score |
| --- | --- | --- |
| Ada | engineer | 9.5 |
| Grace | scientist | 9.8 |

===== json -> markdown =====
**project:** markforge

## formats

- docx
- xlsx
- pptx
- html
```

## API usage

```python
from markforge import convert_file, convert_bytes, convert_text, list_formats

markdown = convert_file("report.docx")                 # dispatch on suffix
markdown = convert_bytes(raw_bytes, ".xlsx")           # bytes + suffix
markdown = convert_text("<h1>Hi</h1>", "html")         # text formats
print(list_formats())  # ('txt', 'md', 'csv', 'tsv', 'json', 'html', 'docx', 'xlsx', 'pptx')
```

Errors are explicit and catchable:

```python
from markforge import ConversionError, UnsupportedFormatError, convert_file

try:
    markdown = convert_file("scan.pdf")
except UnsupportedFormatError as exc:
    print(exc)  # unsupported format: '.pdf'; supported formats: txt, md, ...
except ConversionError as exc:
    print(exc)  # corrupt input, e.g. a .docx that is not a valid ZIP/XML package
```

A minimal RAG-ingestion loop is just batch conversion plus your chunker of choice:

```python
from pathlib import Path
from markforge import convert_file

for path in Path("docs").rglob("*"):
    if path.suffix.lower() in {".docx", ".xlsx", ".pptx", ".html", ".csv"}:
        markdown = convert_file(path)
        # hand `markdown` to your splitter / embedder / vector store
```

## Project structure

```text
markforge/
├── src/markforge/
│   ├── __init__.py      # public API surface
│   ├── __main__.py      # python -m markforge
│   ├── core.py          # convert_file / convert_bytes / convert_text dispatch
│   ├── text_formats.py  # txt, md, csv, tsv, json converters
│   ├── html_format.py   # html.parser-based HTML -> Markdown
│   ├── office.py        # docx / xlsx / pptx via zipfile + XML
│   ├── tables.py        # Markdown table rendering + cell escaping
│   ├── cli.py           # single file, stdin and recursive batch modes
│   └── errors.py        # MarkforgeError, UnsupportedFormatError, ConversionError
├── examples/
│   └── demo.py          # offline HTML/CSV/JSON conversion demo
├── tests/               # pytest suite; Office fixtures generated in tests
├── .github/workflows/ci.yml  # pytest on Python 3.11 / 3.12
├── pyproject.toml
└── LICENSE
```

## Development

```bash
pip install -e . pytest
python -m pytest
python examples/demo.py
```

Tests generate minimal `.docx` / `.xlsx` / `.pptx` fixtures programmatically with `zipfile` + XML strings — no binary fixtures, no network.

## Limitations

- **Text/structure extraction, not layout-perfect conversion.** Fonts, colours, page layout, columns and positioning are intentionally dropped; the output is clean Markdown, not a visual replica.
- **PDF is out of scope for the zero-dependency core.** PDF text extraction needs a real parser; it is a roadmap item behind an optional dependency, not silently approximated.
- **Images are placeholders only.** HTML images keep alt text + source; embedded Office images are not extracted or OCR'd.
- **Office fidelity edges:** XLSX dates/number formats and merged cells, DOCX headers/footers/footnotes, and PPTX speaker notes/charts are not handled yet (see the fidelity table above).
- **Batch name collisions:** `a.txt` and `a.html` in the same folder both map to `a.md`; the later file wins.

## Roadmap

- [ ] Optional PDF support behind an extra (`pip install markforge[pdf]`)
- [ ] XLSX date/number-format handling and merged-cell expansion
- [ ] DOCX image extraction to an assets folder with Markdown references
- [ ] PPTX speaker-notes extraction
- [ ] Front-matter option (source path, format, converted-at) for RAG metadata

Roadmap items are planned work, not shipped features.

## Author

**Osameh Zabihizadeh** — Software Engineer at Vision Vanguard, based in Qeshm, Iran.

- LinkedIn: [linkedin.com/in/osameh-zabihizadeh](https://www.linkedin.com/in/osameh-zabihizadeh)
- GitHub: [github.com/OsamehCode](https://github.com/OsamehCode)

## License

Released under the [MIT License](LICENSE).

<div align="center">
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:000000,100:1a1a1a&height=120&section=footer" alt="" width="100%" />
</div>
