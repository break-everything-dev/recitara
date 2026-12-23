"""Word documents: paragraphs, heading styles and italics out of the zipped XML."""

from lxml import etree

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason, ParagraphKind, SourceRef
from recitara.ingest.archive import joined, local, member, open_zip, xml
from recitara.ingest.document import Block, Document
from recitara.ingest.layout import is_break

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def _on(run: etree._Element, name: str) -> bool:
    found = run.find(f"{_W}rPr/{_W}{name}")
    return found is not None and found.get(f"{_W}val") not in ("0", "false", "none")


def _paragraph(node: etree._Element) -> tuple[str, list[tuple[int, int]]]:
    text = ""
    spans: list[tuple[int, int]] = []
    for run in node.iter(f"{_W}r"):
        if next(run.iterancestors(f"{_W}p"), None) is not node:
            continue  # a text box inside this paragraph has paragraphs of its own
        piece = ""
        for child in run:
            if child.tag == f"{_W}t":
                piece += child.text or ""
            elif child.tag == f"{_W}tab":
                piece += " "
            elif child.tag == f"{_W}br" and child.get(f"{_W}type") != "page":
                piece += "\n"
            elif child.tag == f"{_W}noBreakHyphen":
                piece += "‑"
        if piece and (_on(run, "i") or _on(run, "b")):
            if spans and spans[-1][1] == len(text):
                spans[-1] = (spans[-1][0], len(text) + len(piece))
            else:
                spans.append((len(text), len(text) + len(piece)))
        text += piece
    return text, spans


def _level(node: etree._Element) -> int:
    style = node.find(f"{_W}pPr/{_W}pStyle")
    name = (style.get(f"{_W}val", "") if style is not None else "").lower()
    if name == "title":
        return 1
    digits = name.removeprefix("heading")
    return int(digits) if name.startswith("heading") and digits.isdigit() else 0


def _drop_fallbacks(root: etree._Element) -> None:
    """Word writes a text box twice, once more for older programs: keep one."""
    for fallback in list(root.iter(f"{_MC}Fallback")):
        parent = fallback.getparent()
        if parent is not None and parent.find(f"{_MC}Choice") is not None:
            parent.remove(fallback)


class DocxReader:
    """Reads ``.docx`` files."""

    suffixes: tuple[str, ...] = (".docx",)

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one document. Lines are paragraph numbers: Word has no lines."""
        doc = Document()
        inner = f"{name}!/word/document.xml"
        with open_zip(data, name) as archive:
            root = xml(member(archive, "word/document.xml"), inner)
            _drop_fallbacks(root)
            gap = 3
            for number, node in enumerate(root.iter(f"{_W}p"), 1):
                text, spans = _paragraph(node)
                stripped = text.strip()
                if not stripped:
                    gap += 1
                    continue
                lead = len(text) - len(text.lstrip())
                kind = ParagraphKind.VERSE if "\n" in stripped else ParagraphKind.BODY
                doc.blocks.append(
                    Block(
                        text="\n".join(t for t in stripped.split("\n") if t.strip()),
                        source=SourceRef(file=inner, line=number),
                        emphasis=[
                            (max(0, a - lead), min(len(stripped), b - lead)) for a, b in spans
                        ],
                        kind=ParagraphKind.BREAK if is_break(stripped) else kind,
                        level=_level(node),
                        gap=max(gap, 2 if _level(node) else 0),
                    )
                )
                gap = 0
            names = archive.namelist()
            if "word/footnotes.xml" in names:
                _footnotes(member(archive, "word/footnotes.xml"), name, options, doc)
            if "docProps/core.xml" in names:
                core = xml(member(archive, "docProps/core.xml"), "core.xml")
                for key, tag in (("title", "title"), ("author", "creator")):
                    value = next((joined(n) for n in local(core, tag)), "")
                    if value:
                        doc.metadata[key] = value
        return doc


def _footnotes(data: bytes, name: str, options: IngestOptions, doc: Document) -> None:
    """Footnotes live apart from the text: read them at the end, or report them."""
    inner = f"{name}!/word/footnotes.xml"
    for number, note in enumerate(xml(data, inner).iter(f"{_W}footnote"), 1):
        text = " ".join("".join(t.text or "" for t in note.iter(f"{_W}t")).split())
        if not text:
            continue
        source = SourceRef(file=inner, line=number)
        if options.read_footnotes:
            doc.blocks.append(Block(text=text, source=source))
        else:
            doc.omit(source, text, OmissionReason.FOOTNOTE)
