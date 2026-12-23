"""Finding where chapters begin."""

from collections.abc import Sequence
from itertools import pairwise
from statistics import median

from recitara.contract.patterns import HeadingPattern
from recitara.ingest.document import Block
from recitara.ingest.frontmatter import same_heading
from recitara.ingest.headings import GROUPING, SPECIAL, Candidate, classify, key

_NUMBERED = ("roman", "digit", "roman-title", "digit-title")


def find_starts(
    blocks: list[Block], entries: Sequence[str], after: int = 0, pattern: str = ""
) -> list[int]:
    """Return the indexes of the blocks that open a chapter.

    A pattern from the user decides alone. Otherwise ``Chapter``-style headings are all
    taken, however the contents page words them. Without them, the contents page and a run
    of numbers counting up complete each other. Then come the contents file, markup
    headings and lines in capitals. Prefaces and the like are added to any of them.
    """
    if pattern:
        heading = HeadingPattern(pattern)
        return [i for i, b in enumerate(blocks) if heading.fits(b.text.split("\n")[0])]
    found = {i: c for i, block in enumerate(blocks) if (c := classify(block))}
    keyword = [i for i, c in found.items() if c.family == "keyword"]
    grouping = [i for i in keyword if found[i].keyword in GROUPING]
    titled = _from_contents(blocks, entries, after)
    numbered, restarts = _numbered(blocks, found)
    if len(keyword) > len(grouping):
        # What the contents name before and after the numbered run is front and back matter.
        starts = keyword + [i for i in titled if i < keyword[0] or i > keyword[-1]]
        if len(titled) > 2 * len(keyword):  # a stray "Letter 1" among titled stories
            starts = keyword + titled
    elif numbered and (not titled or not restarts):
        capitals = _from_capitals(blocks, found) if restarts else []
        starts = titled + grouping + (capitals or numbered)
    else:
        starts = (titled and titled + grouping) or (
            grouping or _from_navigation(blocks) or _from_markup(blocks)
        )
        starts = starts or _from_capitals(blocks, found)
    special = [
        i
        for i, block in enumerate(blocks)
        if SPECIAL.fullmatch(block.text)
        and (block.gap >= 2 or block.level or block.nav_title or block.text.isupper())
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
    """The best family of bare or titled numbers that count up, and how often it starts over.

    It must also carry the book: numbered parts of one story among many do not.
    """
    words = [len(block.text.split()) for block in blocks]
    best: list[int] = []
    restarts = 0
    for family in _NUMBERED:
        indexes, last = [], 0
        for i, c in found.items():
            # A missed heading may leave a gap; a stray number must not break the count.
            if c.family == family and (c.number == 1 or last < c.number <= last + 3):
                indexes.append(i)
                last = c.number
        if len(indexes) < 2 or _spacing(blocks, indexes) < 20 or len(indexes) <= len(best):
            continue  # a numbered list has next to nothing between its items
        sizes = [sum(words[a:b]) for a, b in pairwise([*indexes, len(blocks)])]
        uneven = max(sizes) > (0.5 if len(sizes) >= 4 else 0.8) * sum(sizes)
        if uneven or sum(words[: indexes[0]]) > sum(words) / 2:
            continue
        best = indexes
        restarts = sum(found[i].number == 1 for i in indexes[1:])
    return best, restarts


def _from_capitals(blocks: list[Block], found: dict[int, Candidate]) -> list[int]:
    capitals = [i for i, c in found.items() if c.family == "capitals"]
    repeated = {key(blocks[i].text): i for i in capitals}  # the later of two is the heading
    capitals = sorted(repeated.values())
    # A line with next to nothing after it belongs to a title page.
    ends = [*capitals[1:], len(blocks)] if capitals else []
    capitals = [
        i
        for i, end in zip(capitals, ends, strict=True)
        if sum(len(b.text.split()) for b in blocks[i + 1 : end]) >= 40
    ]
    if len(capitals) < 2 or _spacing(blocks, capitals) < 30:
        return []
    return capitals
