"""Clues from the neighbourhood that decide how an abbreviation or number is read."""

import re

from recitara.speechtext.rules import vocabulary

SENTENCE_STARTERS = vocabulary(
    "a after all and as at before but do for from had he her here his how i if in it its my "
    "no not now of on or our she so some that the their then there these they this those to "
    "was we were what when where which while who why with yes yet you your"
)
"""Words that, capitalised, more likely begin a sentence than continue a name."""

NAME = r"[A-ZÀ-ÖØ-ÞŒ][\w'-]*"
"""A capitalised word."""

MONTHS = {
    "Jan": "January",
    "Feb": "February",
    "Mar": "March",
    "Apr": "April",
    "Jun": "June",
    "Jul": "July",
    "Aug": "August",
    "Sep": "September",
    "Sept": "September",
    "Oct": "October",
    "Nov": "November",
    "Dec": "December",
}
MONTH = "(?:January|February|March|April|May|June|July|August|September|October|November|December)"

TITLES = (
    r"(?:Mr|Mrs|Ms|Miss|Mister|Messrs|Dr|Doctor|Sir|Lord|Lady|Madame?|Mme|Mlle|Monsieur|"
    r"Captain|Capt|Colonel|Col|General|Gen|Major|Lieutenant|Lieut|Count|Countess|Baron|"
    r"Baroness|Duke|Duchess|Prince|Princess|Professor|Prof|Father|Aunt|Uncle|M)\.?"
)

_NEARBY = 60
_WORD_BEFORE = re.compile(r"([\w'.-]+)[\s\"“‘(]*$")
_WORD_AFTER = re.compile(r"[\s\"“‘(]*([\w'-]+)")


def word_before(match: re.Match[str]) -> str:
    """Return the word just before the match, or ''."""
    # A paragraph can be a whole chapter long; what matters is close by.
    found = _WORD_BEFORE.search(match.string, max(0, match.start() - _NEARBY), match.start())
    return found[1] if found else ""


def word_after(match: re.Match[str]) -> str:
    """Return the word just after the match, or ''. Punctuation in between hides it."""
    found = _WORD_AFTER.match(match.string, match.end())
    return found[1] if found else ""


def continues_name(word: str) -> bool:
    """Whether ``word`` looks like the next part of a name rather than a new sentence."""
    return word[:1].isupper() and word.lower() not in SENTENCE_STARTERS
