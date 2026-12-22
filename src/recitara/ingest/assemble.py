"""Turning blocks and chapter starts into the canonical ``Chapter`` values."""

import re
from dataclasses import dataclass

from recitara.domain.book import Chapter, Emphasis, OmissionReason, Paragraph, ParagraphKind
from recitara.ingest.document import Block, Document
from recitara.ingest.headings import KEYWORD_LINE, SPECIAL, classify, key

_GROUPING = re.compile(r"(book|part|volume|(the )?\w+(st|nd|rd|th) (book|part))\b", re.I)
_TITLE_PAGE = re.compile(r"copyright|printed|published|press\b|illustrat", re.I)


@dataclass
class Section:
    """One chapter to be: its title, its heading blocks and everything after them."""

    title: str
    heading: list[Block]
    body: list[Block]


def split(doc: Document, starts: list[int], after: int = 0) -> list[Section]:
    """Cut the document at ``starts``; decide what happens to whatever comes before."""
    blocks = doc.blocks
    if not starts:
        return [_section(blocks)] if blocks else []
    sections = [_section(blocks[a:b]) for a, b in zip(starts, [*starts[1:], None], strict=True)]
    merged: list[Section] = []
    pending: Section | None = None
    front = blocks[: starts[0]]
    for position, section in enumerate(sections):
        thin = _is_thin(section)
        if pending:
            title = section.title
            if _GROUPING.match(pending.title):
                title = f"{pending.title}: {title}"
            section = Section(title, pending.heading + pending.body + section.heading, section.body)
            pending = None
        if not thin:
            merged.append(section)
        elif position == len(sections) - 1:
            if merged:
                merged[-1].body += section.heading + section.body
            else:
                merged.append(section)
        elif not merged and not section.body and not _GROUPING.match(section.title):
            front = front + section.heading  # a capitals line on the title page
        else:
            pending = section
    return _front(doc, front, after) + merged


def _is_thin(section: Section) -> bool:
    """Too little under the heading to be a chapter of its own."""
    words = sum(len(block.text.split()) for block in section.body)
    if not words:
        return True
    if not section.heading:  # a signature or half-title that only looked like a heading
        return not section.title and words < 10
    if SPECIAL.fullmatch(section.title):
        return False
    first = section.heading[0]
    if (first.level or first.nav_title) and not _GROUPING.match(section.title):
        return False  # the file says it is a heading
    if _GROUPING.match(section.title):
        return words < 60
    found = classify(first)
    return words < 30 and (found is None or not found.number)


def split_by_unit(doc: Document, names: dict[int, str]) -> list[Section]:
    """One chapter per input file, titled by its first heading or else by its name."""
    sections = []
    for unit, name in names.items():
        blocks = [block for block in doc.blocks if block.unit == unit]
        if not blocks:
            continue
        first = blocks[0]
        headed = first.level or first.nav_title or classify(first) or SPECIAL.fullmatch(first.text)
        section = _section(blocks) if headed else Section(name, [], blocks)
        sections.append(section)
    return sections


def _section(blocks: list[Block]) -> Section:
    first = blocks[0]
    lines = first.text.split("\n")
    heading = bool(
        first.level
        or (first.nav_title and len(first.text) <= 90)
        or classify(first)
        or SPECIAL.fullmatch(first.text)
        or (
            len(blocks) > 1
            and len(first.text) <= 90
            and len(lines) <= 3
            and len(blocks[1].text) > 90
        )
    )
    if not heading:
        return Section(first.nav_title, [], blocks)
    size = 1
    match = KEYWORD_LINE.fullmatch(lines[0])
    bare = len(lines) == 1 and (
        (match and not match["title"]) or re.fullmatch(r"[IVXLC\d]+\.?", lines[0])
    )
    if bare and len(blocks) > 2 and _is_subtitle(blocks[1], first):
        size = 2
    words = " ".join(" ".join(b.text.split()) for b in blocks[:size])
    # A printed "CHAPTER II" is better than a navigation entry that swallowed a caption.
    title = words if not first.nav_title or (match and first.level) else first.nav_title
    return Section(title.strip("_ "), blocks[:size], blocks[size:])


def _is_subtitle(block: Block, after: Block) -> bool:
    text = block.text
    if block.level:
        return block.level > after.level > 0
    capitals = text == text.upper() and any(c.isalpha() for c in text)
    plain = not text.endswith((".", "!", "?", "”", '"')) and not text.startswith(("“", '"'))
    return len(text) <= 80 and block.kind is ParagraphKind.BODY and (capitals or plain)


def _front(doc: Document, blocks: list[Block], after: int) -> list[Section]:
    """A title page is reported; an opening worth hearing becomes a chapter of its own.

    A contents list still here was written to be read (see ``remove_contents``).
    """
    listed = next((i for i, b in enumerate(blocks) if key(b.text).endswith("contents")), None)
    prose = [
        i
        for i, b in enumerate(blocks)
        if len(b.text.split()) >= 25 and not _TITLE_PAGE.search(b.text)
    ]
    epigraph = next(
        (i for i, b in enumerate(blocks) if b.text[:1] in '“"' and len(b.text.split()) >= 8), None
    )
    begin = epigraph
    # A Gutenberg title page can carry a long subtitle; in the user's own file, be readier.
    enough = 100 if "gutenberg.org" in doc.metadata.get("source_url", "") else 25
    if sum(len(blocks[i].text.split()) for i in prose) >= enough:
        begin = prose[0] if begin is None else min(begin, prose[0])
    # What follows the contents list is no longer the title page.
    past = next((i for i in prose if after and i >= after), None)
    if past is not None:
        begin = past if begin is None else min(begin, past)
    if listed is not None and begin is not None:
        begin = min(begin, listed)
    elif begin is None:
        begin = len(blocks)
    else:
        for _ in range(3):  # take the headings that introduce it
            if begin and len(blocks[begin - 1].text) <= 60 and not blocks[begin - 1].level:
                begin -= 1
    for block in blocks[:begin]:
        doc.omit_block(block, OmissionReason.TITLE_PAGE)
    rest = blocks[begin:]
    if not rest:
        return []
    short = (b.text for b in rest[:3] if len(b.text) <= 60 and "\n" not in b.text and key(b.text))
    named = next(short, "")
    return [Section(named.strip("_ ") or "Opening", [], rest)]


def build_chapter(index: int, section: Section, book_title: str) -> Chapter:
    """Lay the blocks out as text with exactly one blank line between paragraphs."""
    parts: list[str] = []
    paragraphs: list[Paragraph] = []
    marked: list[Emphasis] = []
    offset = 0

    def add(text: str, block: Block, kind: ParagraphKind) -> None:
        nonlocal offset
        end = offset + len(text)
        paragraphs.append(
            Paragraph(index=len(paragraphs), start=offset, end=end, kind=kind, source=block.source)
        )
        parts.append(text)
        offset = end + 2

    for block in section.heading:
        at = 0
        for line in block.text.split("\n"):
            marked += _spans(block, at, at + len(line), offset)
            add(line, block, ParagraphKind.HEADING)
            at += len(line) + 1
    for block in section.body:
        marked += _spans(block, 0, len(block.text), offset)
        add(block.text, block, ParagraphKind.HEADING if block.level else block.kind)
    opening = " ".join(section.body[0].text.split()[:8]) if section.body else ""
    return Chapter(
        index=index,
        title=section.title or (book_title if index == 0 else "") or opening or "Untitled",
        text="\n\n".join(parts),
        paragraphs=tuple(paragraphs),
        emphasis=tuple(marked),
    )


def _spans(block: Block, start: int, end: int, offset: int) -> list[Emphasis]:
    return [
        Emphasis(start=offset + max(a, start) - start, end=offset + min(b, end) - start)
        for a, b in block.emphasis
        if max(a, start) < min(b, end)
    ]
