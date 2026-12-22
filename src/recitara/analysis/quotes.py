"""Quotation marks: which ones a book uses for speech, and where quotations begin and end.

This is typography only. Whether a quotation is something somebody says is decided in
``segmentation``.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

Role = Literal["open", "close"]

_DOUBLE = '"“”„‟″＂'
_SINGLE = "'‘’‚‛`´"
_GUILLEMETS = "«»"
_OPENS_BY_SHAPE = "“„‟‘‚‛`«"
_CLOSES_BY_SHAPE = "”’´»"
_DASHES = "—–―-"
_ENDS_SPEECH = ",.!?…;:—–―-"
_ELIDED = re.compile(
    # Words that begin with an apostrophe of their own. Not 'is (his): too often plain "is".
    r"(?:tis|twas|twere|twill|twould|em|un|cause|bout|til|till|nother|im|er|e|ave|ad|ere|"
    r"ow|ome|ouse|ud|neath|gainst|mid|midst|mongst|prentice|ee|\d\ds?)\b",
    re.IGNORECASE,
)
_DASH_START = re.compile(r"\s*(?:[—–―]|--)\s*(?:[^\W_]|[¿¡«“\"…])")


class Marks(StrEnum):
    """The family of marks that encloses speech."""

    DOUBLE = "double"
    SINGLE = "single"
    GUILLEMETS = "guillemets"


@dataclass(frozen=True, slots=True)
class QuoteStyle:
    """How one book marks speech."""

    marks: Marks = Marks.DOUBLE
    dashes: bool = False
    """Speech may also be introduced by a dash at the start of a paragraph."""

    @property
    def characters(self) -> str:
        """Every mark of the family, in all its typographic disguises."""
        return {
            Marks.DOUBLE: _DOUBLE,
            Marks.SINGLE: _SINGLE,
            Marks.GUILLEMETS: _GUILLEMETS,
        }[self.marks]


@dataclass(frozen=True, slots=True)
class Quotation:
    """Offsets of a quotation, marks included."""

    start: int
    end: int
    closed: bool = True
    """False if the paragraph ends before the quotation does."""


def detect_style(paragraphs: Iterable[str]) -> QuoteStyle:
    """Decide from the evidence of the whole book how it marks speech.

    A nested quotation uses the other kind of mark, so the more frequent kind is the outer
    one. Single marks are counted only where they close speech (after punctuation), since
    most of them are apostrophes.
    """
    count = dict.fromkeys(Marks, 0)
    openings = dict.fromkeys(Marks, 0)
    dashed = 0
    for text in paragraphs:
        for i, char in enumerate(text):
            if char in _DOUBLE:
                count[Marks.DOUBLE] += _role(text, i) == "open"
            elif char in _GUILLEMETS:
                count[Marks.GUILLEMETS] += _role(text, i) == "open"
            elif char in "'’" and _closes_strongly(text, i) and not _next_to_double(text, i):
                count[Marks.SINGLE] += 1
        first = text.lstrip()[:1]
        for marks in Marks:
            openings[marks] += bool(first) and first in QuoteStyle(marks).characters
        dashed += _DASH_START.match(text) is not None
    # On a tie guillemets win, because nobody uses them by accident.
    best = max((Marks.GUILLEMETS, Marks.DOUBLE, Marks.SINGLE), key=lambda marks: count[marks])
    if count[best] == 0:
        best = Marks.DOUBLE
    return QuoteStyle(best, dashes=dashed >= 2 and dashed > openings[best])


def starts_with_dash(text: str) -> bool:
    """Whether a paragraph is introduced by a dialogue dash."""
    return _DASH_START.match(text) is not None


def first_mark(text: str, style: QuoteStyle) -> tuple[int, Role] | None:
    """Where the first mark of a paragraph is and what it does. Apostrophes do not count."""
    for i, char in enumerate(text):
        if char not in style.characters:
            continue
        if style.marks is Marks.SINGLE:
            if _opens_speech(text, i):
                return i, "open"
            if _closes_strongly(text, i):
                return i, "close"
        else:
            return i, _role(text, i) or ("close" if text[:i].strip() else "open")
    return None


def begins_with_mark(text: str, style: QuoteStyle) -> bool:
    """Whether a paragraph starts with an opening mark."""
    mark = first_mark(text, style)
    return mark is not None and mark[1] == "open" and not text[: mark[0]].strip()


def find_quotations(text: str, style: QuoteStyle, *, already_open: bool = False) -> list[Quotation]:
    """Find the outer quotations of one paragraph.

    ``already_open`` says that the paragraph begins inside a quotation from the one before.
    Unbalanced marks are resolved within the paragraph, so a misprint never spreads.
    """
    marks = [i for i, char in enumerate(text) if char in style.characters]
    if style.marks is Marks.SINGLE:
        roles = _single_roles(text, marks, already_open=already_open)
    else:
        roles = _roles(text, marks)
    found: list[Quotation] = []
    start = 0 if already_open else None
    depth = 1
    for n, (i, role) in enumerate(roles):
        later = [r for _, r in roles[n + 1 :]]
        if start is None:
            lone_close = role == "close" and later[:1] != ["close"]
            if lone_close:
                continue
            # Two closing marks in a row: the first is an opening one with a stray space.
            start, depth = i, 1
        elif role == "open":
            nested = later.count("close") >= later.count("open") + 2
            if nested:
                depth += 1
            else:  # the closing mark before this one was forgotten
                found.append(Quotation(start, i))
                start = i
        else:
            depth -= 1
            if depth == 0:
                found.append(Quotation(start, i + 1))
                start = None
    if start is not None:
        found.append(Quotation(start, len(text), closed=False))
    return found


# --- Reading one mark ----------------------------------------------------------------


def _opens(text: str, i: int) -> bool:
    before = text[i - 1] if i else " "
    after = text[i + 1 : i + 2]
    if not after or after.isspace():
        return False
    if after in ",.;:!?)]}…" and not text.startswith(("...", "…"), i + 1):
        return False
    return before.isspace() or before in "([{" or before in _DASHES or _is_opening_mark(before)


def _closes(text: str, i: int) -> bool:
    before = text[i - 1] if i else " "
    after = text[i + 1 : i + 2]
    if before.isspace() or before in "([{":
        return False
    return not after or not (after.isalnum() or after in "([{")


def _is_opening_mark(char: str) -> bool:
    return char in _OPENS_BY_SHAPE or char in "\"'"


def _role(text: str, i: int) -> Role | None:
    """Judge by the neighbours first, then by the shape. ``None`` if both are silent.

    Neighbours go first because shapes lie: German closes with what English opens with,
    and automatic "smart quotes" often curl the wrong way.
    """
    opens, closes = _opens(text, i), _closes(text, i)
    if opens != closes:
        return "open" if opens else "close"
    if text[i] in _OPENS_BY_SHAPE:
        return "open"
    if text[i] in _CLOSES_BY_SHAPE:
        return "close"
    return None


def _roles(text: str, marks: list[int]) -> list[tuple[int, Role]]:
    result: list[tuple[int, Role]] = []
    for i in marks:
        role = _role(text, i)
        if role is None:  # a straight mark between two letters or two spaces: alternate
            role = "close" if result and result[-1][1] == "open" else "open"
        result.append((i, role))
    return result


# --- Single marks, most of which are apostrophes ---------------------------------------


def _closes_strongly(text: str, i: int) -> bool:
    """A single mark after punctuation closes speech; an apostrophe never stands there."""
    return i > 0 and text[i - 1] in _ENDS_SPEECH + _DOUBLE and _closes(text, i)


def _next_to_double(text: str, i: int) -> bool:
    return text[i + 1 : i + 2] in tuple(_DOUBLE) or (i > 0 and text[i - 1] in _DOUBLE)


def _single_roles(text: str, marks: list[int], *, already_open: bool) -> list[tuple[int, Role]]:
    result: list[tuple[int, Role]] = []
    opened_at = 0 if already_open else None
    for n, i in enumerate(marks):
        ahead = marks[n + 1 :]
        if _opens(text, i) and text[i] not in "’´":
            # An apostrophe can stand here too ('tis, 'Arry). Speech has an end in sight.
            elided = _ELIDED.match(text, i + 1) is not None
            if elided and opened_at is not None:
                continue
            if (elided or i > 0) and not _end_in_sight(text, ahead, certain=elided):
                continue
            result.append((i, "open"))
            opened_at = i
        elif _closes_strongly(text, i) or (
            opened_at is not None and _closes(text, i) and _is_weak_close(text, i, ahead, opened_at)
        ):
            result.append((i, "close"))
            opened_at = None
    return result


def _opens_speech(text: str, i: int) -> bool:
    """An opening single mark, as opposed to the apostrophe of 'tis."""
    return _opens(text, i) and text[i] not in "’´" and not _ELIDED.match(text, i + 1)


def _end_in_sight(text: str, ahead: list[int], *, certain: bool) -> bool:
    """Whether a closing mark follows before the next opening one.

    ``certain`` accepts only marks that cannot be an apostrophe.
    """
    for i in ahead:
        if _closes_strongly(text, i):
            return True
        if _opens_speech(text, i):
            return False
        if not certain and _closes(text, i):
            return True
    return False


def _is_weak_close(text: str, i: int, ahead: list[int], opened_at: int) -> bool:
    """Whether a mark right after a letter closes, rather than being "boys'" or "goin'".

    If the speech demonstrably closes later on, this one was an apostrophe.
    """
    for j in ahead:
        if _closes_strongly(text, j):
            return False
        if _opens_speech(text, j):
            break
    plural_or_clipped = text[i - 1] in "sn" and re.match(r"\s[a-z]", text[i + 1 : i + 3])
    return not plural_or_clipped or len(text[opened_at:i].split()) <= 3
