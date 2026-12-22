"""Finds the places where a reader may stop: sentence ends, clauses, words.

Every function returns offsets to cut at, so nothing here can lose a character.
"""

import re
from collections.abc import Callable
from itertools import pairwise

_ABBREVIATED = (
    "mr mrs ms dr st prof rev hon capt col gen lt sgt maj messrs mme mlle mm jr sr esq vs viz cf "
    "no nos vol vols ch chap fig pp approx inc ltd co bros mt ft jan feb mar apr jun jul aug sep "
    "sept oct nov dec gov sen rep pres supt hr bde cmdr adm hrs min etc"
)
_ABBREVIATIONS = frozenset(_ABBREVIATED.split())
_SENTENCE_END = re.compile(r"(?P<mark>(?:\.\s){2,}\.|[.!?…]+)[”’\"')\]]*(?P<space>\s+)")
_CLAUSES = (
    re.compile(r"(?:[;:](?=[”’\"')\]\s])|—+|–(?=\s))[”’\"')\]]*\s*"),
    re.compile(r"[,)][”’\"')\]]*\s+"),
    re.compile(r"\s+(?=(?:and|but|or|nor|for|that|which|who|when|while|where|because|as|if)\s)"),
    re.compile(r"\s+"),
)
_MIDDLE = 0.3
"""A clause may be cut this close to its beginning or end before a weaker cut is preferred."""

Length = Callable[[str], int]


def sentence_cuts(text: str) -> list[int]:
    """Return the offsets at which a new sentence starts, without 0 and the end."""
    cuts: list[int] = []
    for match in _SENTENCE_END.finditer(text):
        following = text[match.end() : match.end() + 1]
        if not following or following.islower():
            continue
        if match["mark"] == "." and _is_abbreviation(text[: match.start()]):
            continue
        cuts.append(match.end())
    return cuts


def line_cuts(text: str) -> list[int]:
    """Return the offsets at which a new line of verse starts."""
    return [m.end() for m in re.finditer(r"\n\s*", text) if 0 < m.end() < len(text)]


def split_long(text: str, limit: int, length: Length = len) -> list[str]:
    """Cut ``text`` into pieces of at most ``limit``, at the best places near the middle.

    Never cuts inside a word: a single word longer than the limit is returned whole.
    """
    if length(text) <= limit:
        return [text]
    cut = _best_cut(text)
    if cut is None:
        return [text]
    return [*split_long(text[:cut], limit, length), *split_long(text[cut:], limit, length)]


def halve(text: str) -> list[str]:
    """Cut ``text`` in two at the best place, or return it whole if it is one word."""
    cut = _best_cut(text)
    return [text] if cut is None else [text[:cut], text[cut:]]


def pieces(text: str, cuts: list[int]) -> list[str]:
    """Return ``text`` divided at ``cuts``."""
    edges = [0, *cuts, len(text)]
    return [text[a:b] for a, b in pairwise(edges) if b > a]


def _best_cut(text: str) -> int | None:
    middle = len(text) / 2
    inside = [c for c in sentence_cuts(text) if _speakable(text, c)]
    for pattern in (None, *_CLAUSES):
        found = inside if pattern is None else [m.end() for m in pattern.finditer(text)]
        central = [
            c
            for c in found
            if _speakable(text, c) and _MIDDLE * len(text) <= c <= (1 - _MIDDLE) * len(text)
        ]
        if central:
            return min(central, key=lambda c: abs(c - middle))
    anywhere = [m.end() for m in _CLAUSES[-1].finditer(text) if _speakable(text, m.end())]
    return min(anywhere, key=lambda c: abs(c - middle)) if anywhere else None


def _speakable(text: str, cut: int) -> bool:
    """Whether both sides of a cut have something to say."""
    return any(c.isalnum() for c in text[:cut]) and any(c.isalnum() for c in text[cut:])


def _is_abbreviation(before: str) -> bool:
    """Whether the full stop after ``before`` belongs to an abbreviation or an initial.

    In doubt the answer is yes: two sentences spoken in one go sound fine, one sentence
    torn apart after "Mr." does not.
    """
    word = re.split(r"[\s(\[“‘\"'—–-]", before)[-1]
    if "." in word:
        return True
    return word.lower() in _ABBREVIATIONS or (len(word) == 1 and word.isupper() and word != "I")
