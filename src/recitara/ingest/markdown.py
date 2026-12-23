"""Markdown: headings, emphasis and breaks are markup; the rest is the text."""

import re

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason, ParagraphKind, SourceRef
from recitara.ingest import emphasis
from recitara.ingest.document import Block, Document
from recitara.ingest.encoding import decode
from recitara.ingest.layout import is_break

_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]*)\)")
_HEADING = re.compile(r"(#{1,6})\s+(.*?)\s*#*")


class MarkdownReader:
    """Reads ``.md`` files."""

    suffixes: tuple[str, ...] = (".md", ".markdown")

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one Markdown file."""
        lines = re.split(r"\r\n|\r|\n", decode(data))
        doc = Document()
        start = _front_matter(lines, name, doc)
        group: list[tuple[int, str]] = []
        gap = 3

        def add(number: int, text: str, level: int = 0, verse: bool = False) -> None:
            nonlocal gap
            source = SourceRef(file=name, line=number)
            for image in _IMAGE.findall(text):
                doc.omit(source, image, OmissionReason.ILLUSTRATION)
            text = _IMAGE.sub("", text)
            for link in _LINK.finditer(text):
                doc.omit(source, link[2], OmissionReason.MARKUP)
            text = _LINK.sub(r"\1", text)
            text, spans = emphasis.strip_markup(text, emphasis.MARKDOWN)
            text = re.sub(r"\\([\\`*_{}\[\]()#+.!-])", r"\1", text)
            if text.strip():
                kind = ParagraphKind.VERSE if verse else ParagraphKind.BODY
                doc.blocks.append(
                    Block(text=text, source=source, emphasis=spans, level=level, gap=gap, kind=kind)
                )
                gap = 0

        def flush() -> None:
            if group:
                add(group[0][0], _join([text for _, text in group]))
                group.clear()

        for number, raw in enumerate(lines[start:], start + 1):
            line = re.sub(r"^\s{0,3}(>\s?)+", "", raw)
            if not line.strip():
                flush()
                gap += 1
            elif group and re.fullmatch(r"\s{0,3}(=+|-+)\s*", line):  # underlined heading
                add(group[0][0], _join([t for _, t in group]), 1 if "=" in line else 2)
                group.clear()
            elif match := _HEADING.fullmatch(line.strip()):
                flush()
                add(number, match[2], len(match[1]))
            elif is_break(line):
                flush()
                doc.blocks.append(
                    Block(
                        text=line.strip(),
                        source=SourceRef(file=name, line=number),
                        kind=ParagraphKind.BREAK,
                    )
                )
            else:
                group.append((number, line))
        flush()
        return doc


def _front_matter(lines: list[str], name: str, doc: Document) -> int:
    """Take title and author from a leading ``---`` block; return the line after it."""
    if not lines or lines[0].strip() != "---":
        return 0
    end = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return 0
    for line in lines[1:end]:
        key, _, value = line.partition(":")
        if key.strip() in ("title", "author", "language") and value.strip():
            doc.metadata[key.strip()] = value.strip().strip("\"'")
    source = SourceRef(file=name, line=1)
    doc.omit(source, "\n".join(lines[: end + 1]), OmissionReason.MARKUP)
    return end + 1


def _join(lines: list[str]) -> str:
    """Soft breaks become spaces; two trailing spaces or a backslash keep the break."""
    out = ""
    for line in lines:
        hard = line.endswith(("  ", "\\"))
        out += line.strip().removesuffix("\\").rstrip() + ("\n" if hard else " ")
    return out.strip()
