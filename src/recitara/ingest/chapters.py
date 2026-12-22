"""Finding where chapters begin."""

import re
from collections.abc import Sequence
from itertools import pairwise
from statistics import median

from recitara.ingest.document import Block
from recitara.ingest.frontmatter import same_heading
from recitara.ingest.headings import SPECIAL, Candidate, classify, key

_NUMBERED = ("roman", "digit", "roman-title", "digit-title")


def find_starts(
    blocks: list[Block], entries: Sequence[str], after: int = 0, pattern: str = ""
) -> list[int]:
    """Return the indexes of the blocks that open a chapter.

    A pattern from the user decides alone. Otherwise, in order of trust: the book's own
    table of contents, ``Chapter``-style headings, bare numbers that count up, the titles
    of a navigation file, markup headings, lines in capitals.
    Prefaces and the like are added to any of them.
    """
    if pattern:
        regex = re.compile(pattern)
        return [i for i, b in enumerate(blocks) if regex.search(b.text.split("\n")[0])]
    found = {i: c for i, block in enumerate(blocks) if (c := classify(block))}
    numbered, restarts = _numbered(blocks, found)
    starts = (
        _from_contents(blocks, entries, after)
        or [i for i, c in found.items() if c.family == "keyword"]
        or (numbered if len(numbered) >= 3 and restarts == 0 else [])
        or _from_navigation(blocks)
        or _from_markup(blocks)
        or _from_capitals(blocks, found, numbered, restarts)
    )
    special = [
        i
        for i, block in enumerate(blocks)
        if SPECIAL.fullmatch(block.text) and (block.gap >= 2 or block.level or block.nav_title)
    ]
    merged: list[int] = []
    for i in sorted({*starts, *special}):
        # "EXTRACTS." under "EXTRACTS. (Supplied by …)" is the same heading again.
        if merged and i in special and key(blocks[merged[-1]].text).startswith(key(blocks[i].text)):
            continue
        merged.append(i)
    return merged


def _from_contents(blocks: list[Block], entries: Sequence[str], after: int) -> list[int]:
    """Blocks that the table of contents names; the last one, if a name occurs twice."""
    wanted = list(dict.fromkeys(entries))
    if len(wanted) < 2:
        return []
    exact: dict[str, int] = {}
    headings: dict[str, int] = {}
    loose: dict[str, int] = {}
    for i, block in enumerate(blocks[after:], after):
        text = block.text
        if len(text) > 200:
            continue
        here = key(text)
        heading = block.level or classify(block) or text.split(",")[0].strip('_ “”"').isupper()
        if here in wanted:
            exact[here] = i
            if heading:
                headings[here] = i
        elif heading:
            # A heading may say more, or less, than its contents entry.
            first = key(text.split("\n")[0].split(",")[0])
            if entry := next((e for e in wanted if e == first or same_heading(here, e)), None):
                loose[entry] = i
    matched = loose | exact | headings  # a heading beats a later line that says the same
    return sorted(set(matched.values())) if len(matched) >= max(2, 0.6 * len(wanted)) else []


def _from_navigation(blocks: list[Block]) -> list[int]:
    starts = [i for i, block in enumerate(blocks) if block.nav_title]
    return starts if len(starts) >= 2 else []


def _from_markup(blocks: list[Block]) -> list[int]:
    """The highest heading level used more than once; a lone higher one is the book's title."""
    for level in range(1, 7):
        starts = [i for i, block in enumerate(blocks) if block.level == level]
        if len(starts) >= 2:
            return [i for i, block in enumerate(blocks) if 0 < block.level <= level]
    return [i for i, block in enumerate(blocks) if block.level]


def _spacing(blocks: list[Block], indexes: list[int]) -> float:
    """The typical number of words between one candidate and the next."""
    words = [len(block.text.split()) for block in blocks]
    return median(sum(words[a + 1 : b]) for a, b in pairwise([*indexes, len(blocks)]))


def _numbered(blocks: list[Block], found: dict[int, Candidate]) -> tuple[list[int], int]:
    """The best family of bare or titled numbers that count up, and how often it starts over."""
    best: list[int] = []
    restarts = 0
    for family in _NUMBERED:
        indexes = [i for i, c in found.items() if c.family == family]
        numbers = [found[i].number for i in indexes]
        if len(indexes) < 2 or _spacing(blocks, indexes) < 20:
            continue  # a numbered list has next to nothing between its items
        in_order = sum(b in (a + 1, 1) for a, b in pairwise(numbers))
        if in_order >= 0.75 * (len(numbers) - 1) and len(indexes) > len(best):
            best, restarts = indexes, numbers[1:].count(1)
    return best, restarts


def _from_capitals(
    blocks: list[Block], found: dict[int, Candidate], numbered: list[int], restarts: int
) -> list[int]:
    capitals = [i for i, c in found.items() if c.family == "capitals"]
    repeated = {key(blocks[i].text): i for i in capitals}  # the later of two is the heading
    capitals = sorted(repeated.values())
    if len(capitals) < 2 or _spacing(blocks, capitals) < 30:
        return numbered
    # Numbering that starts again and again belongs to sections inside titled stories.
    return capitals if not numbered or restarts else numbered
