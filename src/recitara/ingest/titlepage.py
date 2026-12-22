"""The title page of a Gutenberg book, and the author's name when only it has it."""

import re
from collections.abc import Collection

from recitara.domain.book import OmissionReason
from recitara.ingest.document import Block, Document
from recitara.ingest.headings import SPECIAL, classify, key

_IMPRINT = re.compile(
    r"copyright|printed|published|publisher|\bpress\b|limited|& co\b|company|edition|impression"
    r"|illustrat|rights reserved|translated by"
    r"|\b(london|new york|boston|chicago|edinburgh|philadelphia)\b",
    re.I,
)
_BY = re.compile(r"(?:written )?by(?:\s+|$)(.*)", re.I | re.S)
_NAME = re.compile(r"(?:[A-Z][\w’'.-]*)(?:\s+(?:[A-Z(][\w’'.)-]*|de|van|von|le)){1,4}")


def byline(blocks: list[Block]) -> str:
    """The name after "by" near the top of the book, or nothing."""
    lines = [line.strip("_ ") for block in blocks[:12] for line in block.text.split("\n")]
    for i, line in enumerate(lines):
        if not (match := _BY.fullmatch(line)):
            continue
        name = (match[1] or (lines[i + 1] if i + 1 < len(lines) else "")).strip("_ ,.")
        if len(name) <= 40 and _NAME.fullmatch(name):
            return name.title() if name.isupper() else name
    return ""


def remove_title_page(doc: Document, title: str, entries: Collection[str]) -> None:
    """Leave out the opening run of title, byline and imprint, if it is clearly that."""
    name = key(title)
    blocks = doc.blocks
    run, sure = 0, False
    for block in blocks:
        if SPECIAL.fullmatch(block.text) or _is_numbered(block):
            break
        if not (_is_credit(block) or _is_line(block, name)):
            break
        sure = sure or _is_credit(block)
        run += 1
    # A line just above the text, or named by the contents, is the first heading, not the title.
    while 0 < run < len(blocks) and not _is_credit(blocks[run - 1]):
        heading = len(blocks[run].text.split()) > 30 or key(blocks[run - 1].text) in entries
        if not heading:
            break
        run -= 1
    if sure and run < len(blocks):
        for block in blocks[:run]:
            doc.omit_block(block, OmissionReason.TITLE_PAGE)
        del blocks[:run]


def _is_credit(block: Block) -> bool:
    """An imprint or a byline."""
    words = len(block.text.split())
    imprint = words <= 40 and bool(_IMPRINT.search(block.text))
    return imprint or (words <= 8 and bool(_BY.fullmatch(block.text.strip("_ "))))


def _is_line(block: Block, name: str) -> bool:
    """The book's name, or any other brief line that is not a sentence."""
    words = len(block.text.split())
    here = key(block.text)
    named = bool(here) and words <= 12 and f" {here} " in f" {name} "
    return named or (words <= 8 and not block.text.rstrip("_").endswith((".", "!", "?", "”", '"')))


def _is_numbered(block: Block) -> bool:
    """A numbered heading, which a title page never is."""
    found = classify(block)
    return bool(found and found.number)
