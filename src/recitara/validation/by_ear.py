"""Checks by ear whether an unusual word was said as intended.

A recogniser that has never met Siobhán writes 'Shivawn' or 'she won', and that is no fault of the
voice. So spellings are not compared at all: what was heard is turned back into sounds, and those
are held against the sounds that the voice was asked for. A word that was spelt out comes back as
'S.H.H.' or 'K. Vasir' and gives itself away.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

from recitara.pronunciation.dictionary import english
from recitara.pronunciation.initials import spelt_out
from recitara.pronunciation.likeness import distance
from recitara.pronunciation.sounds import Phone, Phones, parse
from recitara.pronunciation.suggesting import plain_letters, suggest

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
_SPELT = re.compile(r"(?<![\w'])(?:[A-Z](?:[.\-\s]+|$)){2,}|\b[A-Z]{2,}\b")
_MOST_WORDS = 5
"""A single word is hardly ever heard as more than this many."""


@dataclass(frozen=True, slots=True)
class Heard:
    """What the recogniser made of one word."""

    text: str
    distance: float
    """How many sounds are wrong, roughly; see ``pronunciation.likeness``."""
    share: float
    """The same as a share of the sounds that were asked for."""
    spelt_out: bool
    """Whether letters were named that should have been said."""


def heard_as(line: str, start: int, end: int, ipa: str, transcript: str) -> Heard:
    """Compare one word of ``line`` with what was heard in its place.

    ``line`` is what the voice was given to say, ``start`` and ``end`` say where the word stands
    in it, and ``ipa`` how it should sound.
    """
    before = [match[0].lower() for match in _WORD.finditer(line[:start])]
    after = [match[0].lower() for match in _WORD.finditer(line[end:])]
    tokens = list(_WORD.finditer(transcript))
    words = [match[0].lower() for match in tokens]
    lead, trail = _shared(before, words, from_end=False), _shared(after, words, from_end=True)
    first, last = lead.heard, len(words) - trail.heard
    around = max(0, first), max(first, last)
    stretch = transcript[tokens[around[0]].start() : tokens[around[1] - 1].end()] if (
        around[0] < around[1]
    ) else ""  # fmt: skip
    meant = (
        *_sounds_of(before[len(before) - lead.missed :]),
        *parse(ipa),
        *_sounds_of(after[: trail.missed]),
    )
    if _is_written(line[start:end], stretch) and not lead.missed and not trail.missed:
        return Heard(stretch, 0.0, 0.0, spelt_out=False)
    said = _sounds_of_transcript(stretch)
    wrong = distance(said, meant, mind_stress=False) if said else float(len(meant))
    named = _names_letters(line[start:end], stretch, ipa)
    return Heard(stretch, wrong, wrong / max(1, len(meant)), named)


def _is_written(word: str, stretch: str) -> bool:
    """Whether the recogniser wrote the very word. It knows the name, so it knows its sound."""
    if stretch.isupper() and not word.isupper():
        return False  # 'SHH' is how it writes three letters
    return plain_letters(stretch) == plain_letters(word)


@dataclass(frozen=True, slots=True)
class _Shared:
    heard: int
    """Words of the transcript that belong to the text on this side of the word."""
    missed: int
    """Words of the text next to the word that were not recognised as such."""


def _shared(side: Sequence[str], heard: Sequence[str], *, from_end: bool) -> _Shared:
    """Find how far the transcript follows the text on one side of the word."""
    if from_end:
        side, heard = side[::-1], heard[::-1]
    matcher = SequenceMatcher(None, side, heard, autojunk=False)
    reached = (0, 0)
    for block in matcher.get_matching_blocks():
        if block.size and block.b - reached[1] <= block.a - reached[0] + _MOST_WORDS:
            reached = (block.a + block.size, block.b + block.size)
    # Close to the word, text and transcript may differ by a word or two: count them in.
    return _Shared(reached[1], len(side) - reached[0])


def _sounds_of(words: Sequence[str]) -> Phones:
    return tuple(phone for word in words for phone in _sounds_of_word(word))


@lru_cache(maxsize=8192)
def _sounds_of_word(word: str) -> Phones:
    readings = english().readings(plain_letters(word))
    if readings:
        return readings[0]
    return suggest(word).phones or spelt_out(plain_letters(word)) or ()


def _sounds_of_transcript(text: str) -> Phones:
    phones: list[Phone] = []
    at = 0
    for match in _SPELT.finditer(text):
        phones += _sounds_of(_WORD.findall(text[at : match.start()]))
        phones += spelt_out("".join(re.findall("[A-Za-z]", match[0])))
        at = match.end()
    return (*phones, *_sounds_of(_WORD.findall(text[at:])))


def _names_letters(word: str, stretch: str, ipa: str) -> bool:
    """Whether the transcript has letters where the word should be."""
    if word.isupper() and len(word) > 1 and " " not in ipa and stretch.upper() == word:
        return False
    letters = _SPELT.findall(stretch)
    single = re.findall(r"(?<![\w'])[B-HJ-Z](?![\w'])", stretch)
    return bool(letters or single)
