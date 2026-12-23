"""Which words any speech engine can be trusted with.

Those are the words of the dictionary and what is regularly made of them: 'unhappily' is known
because 'happy' is, 'candlelight' because 'candle' and 'light' are. Everything else, names and
invented words above all, is what engines stumble over.
"""

import re
from functools import lru_cache
from importlib.resources import files

from recitara.pronunciation.dictionary import english
from recitara.speechtext.english.spelling import comparable

_CONTRACTIONS = re.compile(
    r"(?:n't|'ll|'re|'ve|'d|'m|'s|s'|'t|'em|o'clock|ma'am|o'er|e'er|ne'er)$"
)
_APOSTROPHE = re.compile(r"['’ʼ]")
_ENDINGS = tuple(
    (ending, stems.split("|"))
    for ending, stems in (
        ("s", ""), ("es", "|e"), ("ed", "|e"), ("d", ""), ("ing", "|e"), ("ings", "|e"),
        ("ly", "|le"), ("er", "|e"), ("ers", "|e"), ("or", "|e"), ("est", "|e"), ("eth", "|e"),
        ("edst", "|e"), ("ness", ""), ("nesses", ""), ("less", ""), ("lessly", ""),
        ("lessness", ""), ("ful", ""), ("fully", ""), ("fulness", ""), ("ish", "|e"),
        ("ishly", "|e"), ("ment", ""), ("ments", ""), ("able", "|e"), ("ably", "|able"),
        ("y", "|e"), ("ily", "y"), ("like", ""), ("ward", ""), ("wards", ""), ("ship", ""),
        ("ships", ""), ("some", ""), ("wise", ""), ("ism", ""), ("ist", ""), ("ists", ""),
        ("edly", "|e"), ("ingly", "|e"), ("ity", "|e"), ("ous", "|e"), ("ously", "|e"),
        ("iness", "y"), ("ier", "y"), ("iest", "y"), ("ied", "y"), ("ies", "y"), ("iful", "y"),
        ("iless", "y"), ("fold", ""), ("man", ""), ("men", ""), ("in", "ing"),
    )
)  # fmt: skip
"""Endings, and what has to be put in their place to find the word they belong to."""
_BEGINNINGS = (
    "un", "re", "in", "im", "dis", "over", "out", "under", "fore", "mis", "non", "up", "be", "en",
    "super", "sub", "counter", "inter", "pre", "semi", "anti", "after", "half", "self", "well",
)  # fmt: skip
_SHORTEST = 3
"""Letters a word must have before its parts say anything about it."""


def is_common(word: str) -> bool:
    """Whether ordinary books are full of the word. Such a word is never touched."""
    return word.lower() in _common()


def is_familiar_name(word: str) -> bool:
    """Whether the name turns up in many books, like 'London' and 'Elizabeth'."""
    return word.lower() in _names()


@lru_cache(maxsize=65536)
def is_known(word: str) -> bool:
    """Whether the dictionary explains how to say the word, given in any case."""
    word = _APOSTROPHE.sub("'", word).lower()
    if word.endswith("in'"):
        word += "g"
    word = word.replace("in'g", "ing").strip("'")
    if "'" in word:
        stem = _CONTRACTIONS.sub("", word)
        return stem != word and (not stem or is_known(stem) or f"{stem}n" in english())
    return _explained(word) or any(_explained(other) for other in comparable(word) if other != word)


def _explained(word: str) -> bool:
    return _in_dictionary(word) or _is_derived(word) or _is_compound(word)


def _in_dictionary(word: str) -> bool:
    return word in english() or word in _common()


def _is_derived(word: str) -> bool:
    for ending, stems in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= _SHORTEST:
            stem = word.removesuffix(ending)
            doubled = stem[-1] == stem[-2] and _is_ordinary(stem[:-1])
            if doubled or any(_is_ordinary(stem + rest) for rest in stems):
                return True
    return any(
        word.startswith(beginning) and len(word) - len(beginning) >= _SHORTEST
        and (_is_ordinary(rest := word.removeprefix(beginning)) or _is_derived(rest))
        for beginning in _BEGINNINGS
    )  # fmt: skip


def _is_ordinary(word: str) -> bool:
    """Whether endings can be put to it. The dictionary holds 50,000 surnames, which take none."""
    return word in _common() or (word in english() and len(word) > _SHORTEST)


def _is_compound(word: str) -> bool:
    return any(
        word[:cut] in _common() and word[cut:] in _common()
        for cut in range(_SHORTEST, len(word) - _SHORTEST + 1)
    )


@lru_cache(maxsize=1)
def _names() -> frozenset[str]:
    text = (files("recitara.pronunciation") / "data" / "names.txt").read_text(encoding="utf-8")
    return frozenset(text.split())


@lru_cache(maxsize=1)
def _common() -> frozenset[str]:
    text = (files("recitara.pronunciation") / "data" / "common.txt").read_text(encoding="utf-8")
    return frozenset(text.split())
