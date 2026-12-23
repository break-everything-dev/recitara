"""HTML and XHTML, parsed with the standard library so that line numbers are exact."""

import re
from html.parser import HTMLParser

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason, ParagraphKind, SourceRef
from recitara.ingest.document import Block, Document
from recitara.ingest.encoding import decode
from recitara.ingest.headings import KEYWORD_LINE, SPECIAL

_BLOCKS = frozenset(
    [
        "address",
        "article",
        "aside",
        "blockquote",
        "body",
        "caption",
        "center",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    ]
)
_VOID = frozenset(
    [
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    ]
)
_EMPHASIS = frozenset(["i", "em", "b", "strong", "cite"])
_SKIP = frozenset(["script", "style", "template", "svg", "head"])
_IN_HEAD = frozenset(["base", "link", "meta", "noscript", "script", "style", "template", "title"])
_SPACE = re.compile(r"[ \t\r\n\f]+")


def _omission(tag: str, attrs: dict[str, str], options: IngestOptions) -> OmissionReason | None:
    """Why the contents of this element are not read, if they are not."""
    classes = attrs.get("class", "").lower().split()
    ident = attrs.get("id", "").lower()
    kind = f"{attrs.get('epub:type', '')} {attrs.get('role', '')}".lower()
    if "pg-boilerplate" in classes or ident in ("pg-header", "pg-footer"):
        return OmissionReason.LICENCE_BOILERPLATE
    if tag == "nav" or "toc" in kind.split():
        return OmissionReason.TABLE_OF_CONTENTS
    if "pagebreak" in kind or {"pagenum", "pageno", "pagenumber"} & set(classes):
        return OmissionReason.PAGE_NUMBER
    footnote = "footnote" in kind or "noteref" in kind or {"footnote", "fnanchor"} & set(classes)
    if footnote and not options.read_footnotes:
        return OmissionReason.FOOTNOTE
    # Gutenberg's converter writes a picture's description into ``<span id="img_…">``.
    picture = tag in ("figcaption", "caption") or ident.startswith("img_") or "caption" in classes
    if picture and not options.read_captions:
        return OmissionReason.ILLUSTRATION
    return None


class _Collector(HTMLParser):
    def __init__(self, name: str, options: IngestOptions) -> None:
        super().__init__(convert_charrefs=True)
        self.name, self.options = name, options
        self.doc = Document()
        self.anchors: dict[str, int] = {}
        """Element id to the index of the block that starts at or after it."""
        self._stack: list[tuple[str, OmissionReason | None, bool, int]] = []
        self._text = ""
        self._spans: list[tuple[int, int]] = []
        self._line = 0
        self._skipped: list[str] = []
        self._title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        self._close_implied(tag)
        if tag == "meta" and values.get("name", "").lower() == "author" and values.get("content"):
            self.doc.metadata["author"] = " ".join(values["content"].split())
        if tag in _BLOCKS:
            self.flush()
        for anchor in (values.get("id"), values.get("name") if tag == "a" else None):
            if anchor:
                self.anchors[anchor] = len(self.doc.blocks)
        if tag == "br":
            self._text = self._text.rstrip(" ") + "\n" if self._text else ""
        elif tag == "hr" and not (self.doc.blocks and self.doc.blocks[-1].level):
            self._add(Block(text="* * *", source=self._here(), kind=ParagraphKind.BREAK))
        self._title = tag == "title"
        if tag == "html" and values.get("lang"):
            self.doc.metadata["language"] = values["lang"]
        if tag not in _VOID:
            reason = _omission(tag, values, self.options)
            italic = tag in _EMPHASIS and reason is None
            self._stack.append((tag, reason, italic, len(self._text)))

    def _close_implied(self, tag: str) -> None:
        """Close what HTML lets an author leave open: the head, and a paragraph."""
        open_tags = {entry[0] for entry in self._stack}
        if "head" in open_tags and tag not in _IN_HEAD:
            self.handle_endtag("head")
        if "p" in open_tags and tag in _BLOCKS:
            self.handle_endtag("p")

    def handle_endtag(self, tag: str) -> None:
        self._title = False
        if tag not in (entry[0] for entry in self._stack):
            return
        while self._stack:
            if self._stack[-1][0] in _BLOCKS:
                self.flush()  # while the element is still open, so that headings know it
            name, reason, italic, start = self._stack.pop()
            if reason and not any(entry[1] for entry in self._stack):
                text = _SPACE.sub(" ", "".join(self._skipped)).strip()
                self._skipped.clear()
                drawn = reason is OmissionReason.ILLUSTRATION
                if drawn and (KEYWORD_LINE.fullmatch(text) or SPECIAL.fullmatch(text)):
                    self._text += text  # a chapter heading that the printer drew as a picture
                    self._line = self.getpos()[0]
                else:
                    self.doc.omit(self._here(), text, reason)
            if italic and len(self._text) > start:
                self._spans.append((start, len(self._text)))
            if name == tag:
                break

    def handle_data(self, data: str) -> None:
        if self._title:
            self.doc.metadata.setdefault("title", " ".join(data.split()))
        if any(entry[0] in _SKIP for entry in self._stack):
            return
        if any(entry[1] for entry in self._stack):
            self._skipped.append(data)
            return
        preformatted = any(entry[0] == "pre" for entry in self._stack)
        if not self._text.strip() and data.strip():
            leading = data[: len(data) - len(data.lstrip())]
            self._line = self.getpos()[0] + leading.count("\n")
        piece = data if preformatted else _SPACE.sub(" ", data)
        if not preformatted and (not self._text or self._text[-1] in " \n"):
            piece = piece.lstrip(" ")
        self._text += piece

    def _here(self) -> SourceRef:
        return SourceRef(file=self.name, line=self.getpos()[0])

    def _add(self, block: Block) -> None:
        self.doc.blocks.append(block)

    def flush(self) -> None:
        """Close the paragraph being collected."""
        text = self._text.strip()
        lead = len(self._text) - len(self._text.lstrip())
        spans = [(max(0, a - lead), min(len(text), b - lead)) for a, b in self._spans]
        self._text, self._spans = "", []
        self._stack = [(*entry[:3], 0) for entry in self._stack]
        if not text:
            return
        heading = next((t for t, *_ in reversed(self._stack) if re.fullmatch("h[1-6]", t)), "")
        verse = any(entry[0] == "pre" for entry in self._stack) or "\n" in text
        self._add(
            Block(
                text=re.sub(r"\n{2,}", "\n", text),
                source=SourceRef(file=self.name, line=max(1, self._line)),
                emphasis=sorted((a, b) for a, b in spans if b > a),
                level=int(heading[1]) if heading else 0,
                kind=ParagraphKind.VERSE if verse and not heading else ParagraphKind.BODY,
                gap=2 if heading else 1,
            )
        )


def parse_html(data: bytes, name: str, options: IngestOptions) -> tuple[Document, dict[str, int]]:
    """Read markup into blocks, and say which block each element id points at."""
    declared = re.search(rb"(?:charset|encoding)\s*=\s*[\"']?([\w-]+)", data[:1024])
    try:
        text = data.decode(declared[1].decode() if declared else "utf-8")
    except (LookupError, UnicodeDecodeError):
        text = decode(data)
    collector = _Collector(name, options)
    collector.feed(text.removeprefix("\ufeff"))
    collector.close()
    collector.flush()
    return collector.doc, collector.anchors


class HtmlReader:
    """Reads ``.html`` and ``.xhtml`` files."""

    suffixes: tuple[str, ...] = (".html", ".htm", ".xhtml")

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one page."""
        return parse_html(data, name, options)[0]
