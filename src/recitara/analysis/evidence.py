"""Checks quotations against the book.

A model that quotes from memory gets words wrong or makes them up. A quotation counts only
if it is found in the text, and what we keep is the text's own wording, not the model's.
"""

import re
from collections.abc import Iterable
from difflib import SequenceMatcher

from recitara.analysis.passages import BookIndex, Passage
from recitara.domain.book import SourceRef, Span
from recitara.domain.evidence import Evidence

_NEARBY = 3
_SHORT_WORDS = 3
_FUZZY_WORDS = 5
_FUZZY_RATIO = 0.85
_WORD = re.compile(r"\w+(?:['’]\w+)*")
_ELLIPSIS = re.compile(r"\s*(?:\[?(?:\.\s?){3}\]?|…)\s*")
_FOLDED = str.maketrans(
    {**dict.fromkeys('“”„‟"‘’‚‛`´«»', "'"), **dict.fromkeys("—–―", "-"), "_": None, "…": "..."}
)
_TURNS_THE_MEANING = {"not", "no", "never", "nor", "none", "without", "hardly", "scarcely"}


def locate(quote: str, index: BookIndex, number: int) -> Evidence | None:
    """Find ``quote`` near paragraph ``number``, then anywhere in that chapter.

    First as it is, then ignoring line breaks, case and the style of quotation marks, and
    last, close by only, with a word or so different. Quotations of a word or two must be
    close by, because they would be found anywhere.
    """
    quote = quote.strip()
    if not any(char.isalnum() for char in quote):
        return None
    nearby = index.around(number, _NEARBY)
    if not nearby:
        return None
    is_short = len(quote.split()) < _SHORT_WORDS
    home = nearby[0].chapter.index
    chapter = [] if is_short else [p for p in index.passages if p.chapter.index == home]
    for passage in (*nearby, *chapter):
        if (span := _find_exact(quote, passage.text)) or (
            span := _find_folded(quote, passage.text)
        ):
            return _evidence(passage, *span)
    for passage in nearby:
        if (span := _find_with_gap(quote, passage.text)) or (
            span := _find_fuzzy(quote, passage.text)
        ):
            return _evidence(passage, *span)
    return None


def locate_all(quotes: Iterable[tuple[str, int]], index: BookIndex) -> tuple[Evidence, ...]:
    """Every quotation that can be found, without duplicates."""
    found = (locate(quote, index, number) for quote, number in quotes)
    return tuple(dict.fromkeys(e for e in found if e is not None))


def cite(passage: Passage, start: int, end: int) -> Evidence:
    """Evidence for a stretch of a chapter's text that our own code picked."""
    offset = passage.paragraph.start
    return _evidence(passage, max(0, start - offset), min(len(passage.text), end - offset))


def _evidence(passage: Passage, start: int, end: int) -> Evidence:
    text = passage.text
    source = passage.paragraph.source
    # Verse and letters keep their line breaks, so the exact line can be told.
    line = source.line + text.count("\n", 0, start)
    offset = passage.paragraph.start
    return Evidence(
        quote=text[start:end],
        span=Span(chapter=passage.chapter.index, start=offset + start, end=offset + end),
        source=SourceRef(file=source.file, line=line, page=source.page),
    )


def _find_exact(quote: str, text: str) -> tuple[int, int] | None:
    start = text.find(quote)
    while start != -1:
        end = start + len(quote)
        if _is_whole(text, start, end):
            return start, end
        start = text.find(quote, start + 1)
    return None


def _is_whole(text: str, start: int, end: int) -> bool:
    """Whether the borders fall between words: "old" is not in "cold"."""
    begins_inside = start > 0 and text[start - 1].isalnum() and text[start].isalnum()
    ends_inside = end < len(text) and text[end - 1].isalnum() and text[end].isalnum()
    return not begins_inside and not ends_inside


def _fold(text: str) -> tuple[str, list[int]]:
    """Text without the differences that do not matter, and where each character came from."""
    folded: list[str] = []
    origin: list[int] = []
    for i, char in enumerate(text):
        plain = " " if char.isspace() else char.translate(_FOLDED).lower()
        for c in plain:
            if c in " -" and folded and folded[-1] == c:
                continue
            folded.append(c)
            origin.append(i)
    return "".join(folded), origin


def _find_folded(quote: str, text: str) -> tuple[int, int] | None:
    needle = _fold(quote)[0].strip(" '-.,;:!?")
    haystack, origin = _fold(text)
    if not needle:
        return None
    span = _find_exact(needle, haystack)
    if span is None:
        return None
    return origin[span[0]], origin[span[1] - 1] + 1


def _find_with_gap(quote: str, text: str) -> tuple[int, int] | None:
    """Find "She was ... of fifteen": both ends, in order, in one paragraph."""
    parts = [part for part in _ELLIPSIS.split(quote) if len(part.split()) >= 2]
    if len(parts) < 2:
        return None
    first = _find_folded(parts[0], text)
    last = _find_folded(parts[-1], text)
    if first is None or last is None or last[0] < first[1]:
        return None
    return first[0], last[1]


def _find_fuzzy(quote: str, text: str) -> tuple[int, int] | None:
    wanted = [m.group().lower() for m in _WORD.finditer(quote)]
    if len(wanted) < _FUZZY_WORDS:
        return None
    words = list(_WORD.finditer(text))
    lowered = [m.group().lower() for m in words]
    best_ratio, best = 0.0, (0, 0)
    for length in (len(wanted) - 1, len(wanted), len(wanted) + 1):
        for start in range(len(words) - length + 1):
            window = lowered[start : start + length]
            if window[0] not in wanted[:2]:
                continue
            ratio = SequenceMatcher(None, wanted, window, autojunk=False).ratio()
            if ratio > best_ratio and not _TURNS_THE_MEANING & (set(wanted) ^ set(window)):
                best_ratio, best = ratio, (start, start + length)
    if best_ratio < _FUZZY_RATIO:
        return None
    return words[best[0]].start(), words[best[1] - 1].end()
