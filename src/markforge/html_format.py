"""HTML -> Markdown conversion built on :mod:`html.parser` (stdlib only)."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from .tables import escape_cell, finish, markdown_table

_SKIP_TAGS = {
    "script", "style", "nav", "head", "noscript", "svg", "iframe",
    "form", "button", "select", "textarea", "input", "link", "meta",
    "title", "template", "object", "embed", "canvas", "video", "audio",
}
_VOID_TAGS = {"br", "hr", "img", "meta", "link", "input", "col", "wbr"}
_BLOCK_TAGS = {
    "p", "div", "section", "article", "main", "header", "footer", "aside",
    "figure", "figcaption", "address", "details", "summary", "fieldset",
}
_HEADINGS = {f"h{i}": i for i in range(1, 7)}


class _Node:
    """A tiny DOM node: tag, attributes and ordered children (nodes/text)."""

    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag: str, attrs: dict[str, str]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []


class _TreeBuilder(HTMLParser):
    """Build a forgiving DOM-lite tree; mismatched tags never raise."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", {})
        self._stack: list[_Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        # HTML allows omitted </p> and </li>; close them implicitly.
        if tag in _BLOCK_TAGS | set(_HEADINGS) | {"ul", "ol", "table", "pre", "blockquote"}:
            while self._stack[-1].tag == "p":
                self._stack.pop()
        if tag == "li":
            while self._stack[-1].tag == "li":
                self._stack.pop()
        node = _Node(tag, {k.lower(): (v or "") for k, v in attrs})
        self._stack[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag.lower(), {k.lower(): (v or "") for k, v in attrs})
        self._stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                return

    def handle_data(self, data: str) -> None:
        self._stack[-1].children.append(data)


def _wrap(text: str, marker: str) -> str:
    """Wrap stripped *text* in *marker*, keeping outer whitespace outside."""
    stripped = text.strip()
    if not stripped:
        return text
    leading = " " if text[:1].isspace() else ""
    trailing = " " if text[-1:].isspace() else ""
    return f"{leading}{marker}{stripped}{marker}{trailing}"


def _inline_code(text: str) -> str:
    """Render inline code, widening the backtick fence when needed."""
    text = text.strip()
    if not text:
        return ""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def _inline(node: _Node | str) -> str:
    """Render a node (or text) as inline Markdown."""
    if isinstance(node, str):
        return re.sub(r"\s+", " ", node)
    tag = node.tag
    if tag in _SKIP_TAGS:
        return ""
    if tag == "br":
        return "  \n"
    if tag == "img":
        alt = node.attrs.get("alt", "").strip()
        src = node.attrs.get("src", "").strip()
        return f"![{alt}]({src})" if src else (f"![{alt}]" if alt else "")
    inner = "".join(_inline(child) for child in node.children)
    if tag in {"strong", "b"}:
        return _wrap(inner, "**")
    if tag in {"em", "i"}:
        return _wrap(inner, "*")
    if tag in {"del", "s", "strike"}:
        return _wrap(inner, "~~")
    if tag == "code":
        return _inline_code(inner)
    if tag == "a":
        href = node.attrs.get("href", "").strip()
        label = inner.strip()
        if not href or href.startswith(("#", "javascript:")):
            return inner
        return f"[{label or href}]({href})"
    return inner


def _text_content(node: _Node) -> str:
    """Plain text of a subtree (used for ``<pre>``)."""
    parts: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag == "br":
            parts.append("\n")
        elif child.tag not in _SKIP_TAGS:
            parts.append(_text_content(child))
    return "".join(parts)


def _render_list(node: _Node, depth: int) -> str:
    """Render a ``<ul>``/``<ol>`` with nested lists indented by level."""
    lines: list[str] = []
    index = 0
    for child in node.children:
        if not isinstance(child, _Node) or child.tag != "li":
            continue
        index += 1
        marker = f"{index}." if node.tag == "ol" else "-"
        inline_parts: list[str] = []
        nested: list[str] = []
        for part in child.children:
            if isinstance(part, _Node) and part.tag in {"ul", "ol"}:
                nested.append(_render_list(part, depth + 1))
            elif isinstance(part, _Node) and part.tag in _BLOCK_TAGS:
                inline_parts.append(_inline(part).strip())
            else:
                inline_parts.append(_inline(part))
        text = re.sub(r"[ \t]+", " ", "".join(inline_parts)).strip()
        lines.append(f"{'  ' * depth}{marker} {text}".rstrip())
        lines.extend(nested)
    return "\n".join(lines)


def _render_table(node: _Node) -> str:
    """Render a ``<table>``; the first row becomes the header row."""
    rows: list[list[str]] = []

    def collect(current: _Node) -> None:
        for child in current.children:
            if not isinstance(child, _Node):
                continue
            if child.tag == "tr":
                cells = [
                    _inline(cell).strip()
                    for cell in child.children
                    if isinstance(cell, _Node) and cell.tag in {"th", "td"}
                ]
                if cells:
                    rows.append(cells)
            elif child.tag in {"thead", "tbody", "tfoot"}:
                collect(child)

    collect(node)
    # markdown_table escapes pipes; cells are already inline Markdown.
    return markdown_table(rows) if rows else ""


def _blocks(node: _Node) -> list[str]:
    """Render a node's children as a list of Markdown blocks."""
    blocks: list[str] = []
    inline_buffer: list[str] = []

    def flush() -> None:
        text = re.sub(r"[ \t]+", " ", "".join(inline_buffer)).strip()
        inline_buffer.clear()
        if text:
            blocks.append(text)

    for child in node.children:
        if isinstance(child, str):
            if child.strip() or inline_buffer:
                inline_buffer.append(re.sub(r"\s+", " ", child))
            continue
        tag = child.tag
        if tag in _SKIP_TAGS:
            continue
        if tag in _HEADINGS:
            flush()
            text = _inline(child).strip()
            if text:
                blocks.append("#" * _HEADINGS[tag] + " " + text)
        elif tag in {"ul", "ol"}:
            flush()
            rendered = _render_list(child, 0)
            if rendered.strip():
                blocks.append(rendered)
        elif tag == "table":
            flush()
            rendered = _render_table(child)
            if rendered:
                blocks.append(rendered)
        elif tag == "pre":
            flush()
            code = _text_content(child).strip("\n")
            lang = ""
            for cls in child.attrs.get("class", "").split():
                if cls.startswith("language-"):
                    lang = cls.removeprefix("language-")
            if code.strip():
                fence = "```" if "```" not in code else "````"
                blocks.append(f"{fence}{lang}\n{code}\n{fence}")
        elif tag == "blockquote":
            flush()
            inner = "\n\n".join(_blocks(child)) or _inline(child).strip()
            if inner:
                blocks.append("\n".join(f"> {line}" if line else ">" for line in inner.split("\n")))
        elif tag == "hr":
            flush()
            blocks.append("---")
        elif tag == "p":
            flush()
            text = _inline(child).strip()
            if text:
                blocks.append(text)
        elif tag in _BLOCK_TAGS or tag in {"html", "body", "root", "li", "dl", "dt", "dd"}:
            flush()
            blocks.extend(_blocks(child))
        else:  # inline element at block level
            inline_buffer.append(_inline(child))
    flush()
    return blocks


def convert_html(text: str) -> str:
    """Convert HTML to clean Markdown.

    Headings, paragraphs, lists, links, images (alt + src), tables,
    ``pre``/``code`` and blockquotes are preserved; ``script``, ``style``,
    ``nav`` and other page chrome are stripped.
    """
    parser = _TreeBuilder()
    parser.feed(text)
    parser.close()
    return finish(_blocks(parser.root))


# Re-exported for tests / callers that escape table cells from HTML.
__all__ = ["convert_html", "escape_cell"]
