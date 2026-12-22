"""Contents lists without a "Contents" line above them, told apart by what follows."""

import re

from recitara.domain.book import OmissionReason
from recitara.ingest.document import Block, Document
from recitara.ingest.headings import Candidate, classify, key

_SHORT = 40
# "XXI      THE EXPEDITION": numbers set in a column of their own.
_COLUMN_ENTRY = re.compile(r"(?<!\S)(?:[IVXLC]+|\d{1,3})\.? {2,}(?=[A-Z])")


def _identity(found: Candidate) -> tuple[str, str, int]:
    return (found.family, found.keyword, found.number)


def remove_listed_headings(doc: Document) -> list[str]:
    """Take out runs of headings with next to nothing behind each that all turn up again.

    A chapter has a text; a line of a contents list has at most a summary, and its number
    comes round a second time. Returns the entries, as ``remove_contents`` does.
    """
    columns = [b for b in doc.blocks if len(_COLUMN_ENTRY.findall(b.text)) >= 5]
    _omit(doc, columns)
    blocks = doc.blocks = [b for b in doc.blocks if b not in columns]
    found = [(i, c) for i, block in enumerate(blocks) if (c := classify(block)) and c.number]
    ends = [i for i, _ in found[1:]] + [len(blocks)] * bool(found)
    listed: list[bool] = []
    later: set[tuple[str, str, int]] = set()
    for (i, candidate), end in zip(reversed(found), reversed(ends), strict=True):
        short = sum(len(b.text.split()) for b in blocks[i + 1 : end]) < _SHORT
        listed.append(short and _identity(candidate) in later)
        later.add(_identity(candidate))
    listed.reverse()
    cuts: list[tuple[int, int]] = []
    start = 0
    while start < len(found):
        stop = start
        while stop < len(found) and listed[stop]:
            stop += 1
        if stop - start >= 3:
            last = found[stop - 1][0] + 1
            # The final entry is followed by whatever opens the book: judge it by its number.
            if stop < len(found):
                i, candidate = found[stop]
                before = found[stop - 1][1].number
                again = any(_identity(c) == _identity(candidate) for _, c in found[stop + 1 :])
                if again and candidate.number == before + 1:
                    last = i + 1
            cuts.append((found[start][0], _past_unnumbered(blocks, last)))
        start = stop + 1
    entries: list[str] = []
    for first, last in reversed(cuts):
        for block in blocks[first:last]:
            lines = block.text.split("\n")
            entries += [key(line) for line in (lines if classify(block) else [block.text])]
        _omit(doc, blocks[first:last])
        del blocks[first:last]
    return entries


def _past_unnumbered(blocks: list[Block], end: int) -> int:
    """Take in the closing entries that have no number but are headings again later."""
    while end < len(blocks):
        text = blocks[end].text
        repeated = any(key(b.text) == key(text) for b in blocks[end + 1 :])
        if text != text.upper() or len(text) > 200 or not repeated:
            break
        end += 1
    return end


def _omit(doc: Document, blocks: list[Block]) -> None:
    for block in blocks:
        doc.omit_block(block, OmissionReason.TABLE_OF_CONTENTS)
