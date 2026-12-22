"""Material that is listed rather than read: contents, picture lists, transcriber notes."""

import re

from recitara.domain.book import OmissionReason
from recitara.ingest.document import Block, Document
from recitara.ingest.headings import SPECIAL, classify, key

_CONTENTS = re.compile(r"(a |the )?(table of )?contents( of .{0,40})?")
_PICTURES = re.compile(r"(list of )?(the )?illustrations")
_PAGED = re.compile(r".*\S(\s{3,}|\s?(\. ?){3,}\s*)(\d{1,4}|[ivxl]{1,7})")
_NOTE = re.compile(
    r"_?((original )?transcriber['’]?s?['’]? ?notes?\b|produced by |e-?text prepared by "
    r"|note: project gutenberg)",
    re.I,
)
_PROSE = 160
_PAGE_COLUMN = re.compile(r"(\s{2,}|(\s?\.){2,}\s*)(\d{1,4}|[ivxl]{1,7})\s*$")


def remove_notes(doc: Document) -> None:
    """Take out transcriber's notes: the note and what follows it, up to the next gap."""
    kept: list[Block] = []
    inside = False
    length = 0
    for block in doc.blocks:
        starts = bool(_NOTE.match(block.text))
        if inside and not starts:
            length += 1
            inside = length <= 8 and block.gap < 3 and not block.level and classify(block) is None
        if starts:
            # A heading-like first line announces a section; a sentence is the whole note.
            inside = len(block.text) < 60
            length = 0
        if starts or inside:
            doc.omit_block(block, OmissionReason.TRANSCRIBER_NOTE)
        else:
            kept.append(block)
    doc.blocks = kept


def remove_page_lists(doc: Document) -> None:
    """Take out runs of lines that end in page numbers: a printed list of pictures."""
    run: list[Block] = []
    kept: list[Block] = []

    def settle() -> None:
        if sum(block.text.count("\n") + 1 for block in run) >= 4:
            if kept and key(kept[-1].text) == "page":  # the column heading
                run.insert(0, kept.pop())
            for block in run:
                doc.omit_block(block, OmissionReason.TABLE_OF_CONTENTS)
        else:
            kept.extend(run)
        run.clear()

    for block in doc.blocks:
        if all(_PAGED.fullmatch(line) for line in block.text.split("\n")):
            run.append(block)
        else:
            settle()
            kept.append(block)
    settle()
    doc.blocks = kept


def remove_contents(doc: Document) -> tuple[list[str], int]:
    """Take out the table of contents and list of illustrations.

    Returns the contents entries and the block after which the things they name begin.
    """
    entries: list[str] = []
    after = 0
    at = 0
    while at < len(doc.blocks):
        title = key(doc.blocks[at].text.split("\n")[0])
        listing = _CONTENTS.fullmatch(title)
        if not listing and not _PICTURES.fullmatch(title):
            at += 1
            continue
        end = _repeat(doc.blocks, at) if listing else None
        if end is None:
            end = _until_prose(doc.blocks, at)
        region = doc.blocks[at:end]
        # A contents list with paragraphs of commentary all through it is something the author
        # wrote. One paragraph after the list is where the book begins.
        prose = [i for i, block in enumerate(region) if _is_prose(block)]
        annotated = len(prose) >= 3
        if prose and not annotated:
            end = at + prose[0]
            region = doc.blocks[at:end]
        if listing:
            entries += _entries(region, annotated)
        if annotated:
            at = after = end
            continue
        reason = OmissionReason.TABLE_OF_CONTENTS if listing else OmissionReason.ILLUSTRATION
        for block in region:
            doc.omit_block(block, reason)
        del doc.blocks[at:end]
        after = at
    return entries, after


def _entries(region: list[Block], annotated: bool) -> list[str]:
    """The headings a contents list names: each short line, or a wrapped short block."""
    found = []
    for i, block in enumerate(region):
        lines = block.text.split("\n")
        if i == 0:
            lines = lines[1:]
        if annotated:  # between commentary, only headings set in capitals are entries
            lines = [line for line in lines if line == line.upper()]
        found += [
            key(_PAGE_COLUMN.sub("", line))
            for line in lines
            if len(line) <= (_PROSE + 40 if line == line.upper() else 100)
        ]
    return [entry for entry in found if entry]


def _is_prose(block: Block) -> bool:
    text = block.text
    return len(text) > _PROSE and "\n" not in text and text != text.upper()


def same_heading(one: str, other: str) -> bool:
    """Whether two keys name the same heading, allowing one to carry a subtitle."""
    short, long = sorted((one, other), key=len)
    return long == short or (" " in short and long.startswith(short + " "))


def _repeat(blocks: list[Block], at: int) -> int | None:
    """Where the book begins: the first block that repeats one of the first contents entries."""
    first: list[str] = []
    seen = 0
    for i in range(at, min(len(blocks), at + 1500)):
        lines = blocks[i].text.split("\n")
        keys = [key(line) for line in (lines[1:] if i == at else lines)]
        if i > at and first:
            here = (key(blocks[i].text), key(lines[0]))
            if any(same_heading(h, entry) or h == entry for h in here for entry in first):
                long = sum(len(b.text) for b in blocks[at:i])
                return i if long < 0.2 * sum(len(b.text) for b in blocks) else None
        if seen < 3 and all(len(line) <= _PROSE for line in lines):
            first += [k for k in keys if k][: 3 - seen]
            seen = len(first)
    return None


def _until_prose(blocks: list[Block], at: int) -> int:
    """Without a repeated entry, the list ends where real paragraphs begin."""
    end = at + 1
    while end < len(blocks) and not _is_prose(blocks[end]):
        end += 1
    if end == len(blocks):
        return at + 1
    while end > at + 1:
        before = blocks[end - 1]
        heading = classify(before)
        if not (before.gap >= 3 or before.level or SPECIAL.fullmatch(before.text) or heading):
            break
        end -= 1
        if before.gap >= 3:
            break
    return end


_PRINTER = re.compile(r"\b(press|printed|printers?|& co)\b", re.I)
_NOTES_HEADING = ("footnotes", "endnotes")


def remove_end_matter(doc: Document, read_footnotes: bool) -> None:
    """Take out a closing list of footnotes, and the printer's imprint after the last words."""
    blocks = doc.blocks
    at = next(
        (i for i in range(len(blocks) // 2, len(blocks)) if key(blocks[i].text) in _NOTES_HEADING),
        None,
    )
    if at is not None and not read_footnotes:
        end = at + 1
        while end < len(blocks) and classify(blocks[end]) is None:
            end += 1
        for block in blocks[at:end]:
            doc.omit_block(block, OmissionReason.FOOTNOTE)
        del blocks[at:end]
    while blocks and len(blocks) > 1:
        last = blocks[-1].text
        if len(last.split()) > 25 or not _PRINTER.search(last):
            break
        doc.omit_block(blocks.pop(), OmissionReason.MARKUP)
