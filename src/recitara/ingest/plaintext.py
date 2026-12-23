"""Plain text: decode, take out what Gutenberg added, and rebuild paragraphs from lines."""

import re
from bisect import bisect_right
from itertools import accumulate

from recitara.contract.patterns import HeadingPattern
from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason, ParagraphKind, SourceRef
from recitara.ingest import emphasis
from recitara.ingest.cleanup import find_cuts, find_licence
from recitara.ingest.document import Block, Document
from recitara.ingest.encoding import decode
from recitara.ingest.layout import Line, arrange, is_break, wrap_width

_UNWRAPPED = 120


class TextReader:
    """Reads ``.txt`` files, Gutenberg's included."""

    suffixes: tuple[str, ...] = (".txt", ".text")

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one text file."""
        lines = re.split(r"\r\n|\r|\n", decode(data))
        doc = Document()
        licence = find_licence(lines)
        doc.metadata = licence.metadata
        for first, last in ((0, licence.first), (licence.last, len(lines))):
            doc.omit(
                SourceRef(file=name, line=first + 1),
                "\n".join(lines[first:last]).strip(),
                OmissionReason.LICENCE_BOILERPLATE,
            )
        kept = _apply_cuts(lines[licence.first : licence.last], licence.first, name, options, doc)
        doc.blocks = _blocks(kept, name, options)
        return doc


def _apply_cuts(
    lines: list[str], offset: int, name: str, options: IngestOptions, doc: Document
) -> list[Line]:
    """Remove the unread spans; a line that they empty disappears altogether."""
    body = "\n".join(lines)
    starts = [0, *accumulate(len(line) + 1 for line in lines)]
    cuts = find_cuts(body, options)
    for start, end, reason in cuts:
        source = SourceRef(file=name, line=offset + bisect_right(starts, start))
        doc.omit(source, body[start:end], reason)
    kept: list[Line] = []
    index = 0
    for number, line in enumerate(lines):
        begin, finish = starts[number], starts[number] + len(line)
        while index < len(cuts) and cuts[index][1] <= begin:
            index += 1
        pieces, at, touched = [], begin, False
        for start, end, _ in cuts[index:]:
            if start > finish:
                break
            pieces.append(body[at : max(at, start)])
            at, touched = max(at, min(end, finish)), True
        pieces.append(body[at:finish])
        text = "".join(pieces)
        if not touched or text.strip():
            kept.append(Line(offset + number + 1, text.rstrip()))
    return kept


def _blocks(lines: list[Line], name: str, options: IngestOptions) -> list[Block]:
    """Group lines at blank lines, then decide which line breaks are meant."""
    width = wrap_width([line.text for line in lines])
    pattern = HeadingPattern(options.chapter_pattern) if options.chapter_pattern else None
    blocks: list[Block] = []
    group: list[Line] = []
    gap = 3

    def flush() -> None:
        nonlocal gap
        if not group:
            return
        source = SourceRef(file=name, line=group[0].number)
        text, kind = arrange(group, width)
        blocks.append(Block(text=text, source=source, kind=kind, gap=gap))
        group.clear()
        gap = 0

    for line in lines:
        stripped = line.text.strip()
        if not stripped:
            flush()
            gap += 1
            continue
        alone = is_break(stripped) or bool(pattern and pattern.fits(stripped))
        if alone or width > _UNWRAPPED:
            flush()
        group.append(line)
        if alone or width > _UNWRAPPED:
            flush()
    flush()
    _mark_emphasis(blocks)
    return blocks


def _mark_emphasis(blocks: list[Block]) -> None:
    spoken = [block for block in blocks if block.kind is not ParagraphKind.BREAK]
    for block in spoken:
        block.text, block.emphasis = emphasis.strip_markup(block.text, emphasis.GUTENBERG)
    texts = [block.text for block in spoken]
    spans = [block.emphasis for block in spoken]
    emphasis.carry_across_blocks(texts, spans)
    for block, text, marked in zip(spoken, texts, spans, strict=True):
        block.text, block.emphasis = text, marked
