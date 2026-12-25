"""Saying so when the chapters may be wrong."""

import re
from collections.abc import Sequence
from itertools import pairwise
from statistics import median

from recitara.domain.book import Chapter, Omission, OmissionReason
from recitara.ingest.headings import GROUPING, KEYWORD_LINE, SPECIAL, number_value

_LISTED = 4
_COUNTED = ("chapter", "stave", "letter", "canto")


def skipped_warnings(omissions: Sequence[tuple[int, Omission]]) -> list[str]:
    """A sentence about files that were given but not read."""
    names = [o.source.file for _, o in omissions if o.reason is OmissionReason.SKIPPED_FILE]
    if not names:
        return []
    listed = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")
    return [f"Not read: {listed}. If a chapter is among them, convert it and add the book again."]


_COPYRIGHTED = re.compile(r"This is a _?COPYRIGHTED_? Project Gutenberg", re.I)
"""What Gutenberg writes above the few thousand books that are not free, in all its versions."""


def rights_warnings(omissions: Sequence[tuple[int, Omission]]) -> list[str]:
    """A sentence about a book of Gutenberg that is under copyright. Most people expect none."""
    headers = (o.text for _, o in omissions if o.reason is OmissionReason.LICENCE_BOILERPLATE)
    if not any(_COPYRIGHTED.search(header) for header in headers):
        return []
    return [
        "This book is under copyright, unlike most of Project Gutenberg. The notice at its "
        "beginning says what is allowed: read it before you pass an audiobook on."
    ]


def doubts(chapters: Sequence[Chapter], entries: Sequence[str]) -> list[str]:
    """Gaps in the numbering, contents entries without a chapter and odd lengths."""
    found: list[str] = []
    numbered: dict[str, list[int]] = {}
    for chapter in chapters:
        first = chapter.title.split(": ")[-1]
        if (match := KEYWORD_LINE.match(first)) and match["kw"].lower() not in GROUPING:
            numbered.setdefault(match["kw"].lower(), []).append(number_value(match["num"]))
    for keyword, numbers in numbered.items():
        for before, after in pairwise(numbers):
            if after > before + 1:
                found.append(
                    f"The {keyword} numbers jump from {before} to {after}: a heading may "
                    "have been missed."
                )
    matches = [m for e in entries if (m := KEYWORD_LINE.match(e)) and m["kw"] in _COUNTED]
    listed = len(matches)
    distinct = len({(m["kw"], m["num"]) for m in matches})
    have = sum(len(numbers) for numbers in numbered.values())
    # Numbering may start again in each volume, so count lines unless they repeat whole.
    expected = distinct if distinct >= have else min(listed, have)
    if have and expected >= _LISTED and have < expected:
        found.append(f"The contents page lists {expected} chapters, {have} were found.")
    lengths = [len(chapter.text.split()) for chapter in chapters]
    if len(lengths) >= 5:
        usual = median(lengths)
        for index, (chapter, length) in enumerate(zip(chapters, lengths, strict=True)):
            inner = 0 < index < len(chapters) - 1 and not SPECIAL.fullmatch(chapter.title)
            if length > max(5 * usual, 8000):
                found.append(
                    f"“{chapter.title}” is much longer than the other chapters: a heading "
                    "inside it may have been missed."
                )
            elif inner and length < min(usual / 10, 120) and not KEYWORD_LINE.match(chapter.title):
                found.append(f"“{chapter.title}” is very short: it may not be a chapter.")
    elif len(lengths) == 1 and lengths[0] > 12000:
        found.append("No chapter headings were found, so the whole book is one chapter.")
    return found[:6]
