"""Checks by ear whether an unusual word was said as intended.

A recogniser that has never met Siobhán writes 'Shivawn' or 'she won', and that is no fault of the
voice. So spellings are not compared at all: what was heard is turned back into sounds, and those
are held against the sounds that the voice was asked for. A word that was spelt out comes back as
'S.H.H.' or 'K. Vasir' and gives itself away.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from types import MappingProxyType

from recitara.domain.report import Verdict, WordCheck
from recitara.ports import SaidAs
from recitara.pronunciation.dictionary import english
from recitara.pronunciation.initials import spelt_out
from recitara.pronunciation.lettering import Letters, letters_in
from recitara.pronunciation.likeness import RIGHT, distance
from recitara.pronunciation.on_purpose import attempts
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import SPACE, Phone, Phones, parse, to_ipa
from recitara.pronunciation.suggesting import plain_letters, suggest
from recitara.speechtext import Stammer, stammers, to_spoken
from recitara.validation.on_purpose import as_the_line_has_it

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
_SPELT = re.compile(r"(?<![\w'])(?:[A-Z](?:[.\-\s]+|$)){2,}|\b[A-Z]{2,}\b")
_LONE_CONSONANT = re.compile(r"(?<![\w'])[B-DF-HJ-NP-TV-Z](?![\w'])")
_MOST_WORDS = 5
"""A single word is hardly ever heard as more than this many."""
_WRONG = 0.6
_ODD = 0.45
"""Shares of the sounds that differ. Of 160 difficult words that Kokoro was told how to say, two
were heard with more than 0.6 wrong and three with more than 0.45: the recogniser is no phonetician.
A word said by the wrong rules is seldom further away than that either, so this finds letters that
were named and words that were garbled, but no wrong vowel."""
_ENOUGH = 3
"""Of fewer sounds, as in 'Shh', a recogniser makes anything."""


@dataclass(frozen=True, slots=True)
class _Asked:
    """A stretch of the line with the sounds that would be right for it."""

    start: int
    end: int
    sounds: tuple[str, ...]
    on_purpose: Letters | Stammer | None = None
    """What it is if it is no word. A word must not be named letter by letter."""


def check_words(
    line: str, sounds: Sequence[SaidAs], transcript: str
) -> tuple[tuple[WordCheck, ...], str]:
    """Check every word of ``line`` whose sound the voice was told, and letters meant as letters.

    Also returns the transcript with those that were said as intended in their written form, so
    that the comparison with the page does not stumble over them again.
    """
    checks = []
    asked = _asked_for(line, sounds)
    transcript = as_the_line_has_it(line, transcript)
    known = {
        one.start: parse(one.sounds[0])
        for one in asked
        if _WORD.fullmatch(line[one.start : one.end])
    }
    for one in asked:
        heard = min(
            (heard_as(line, one.start, one.end, ipa, transcript, known) for ipa in one.sounds),
            key=lambda heard: heard.share,
        )
        if one.on_purpose is None or not heard.is_written:
            verdict = _verdict(heard, len(parse(one.sounds[0])), one.on_purpose)
            checks.append(
                WordCheck(
                    word=line[one.start : one.end],
                    meant=one.sounds[0],
                    respelling=respelling(parse(one.sounds[0])),
                    heard=heard.text,
                    verdict=verdict,
                )
            )
            if verdict is Verdict.PASS and heard.text:
                transcript = f"{transcript[: heard.start]}{heard.written}{transcript[heard.end :]}"
    return tuple(checks), transcript


def _asked_for(line: str, sounds: Sequence[SaidAs]) -> list[_Asked]:
    asked = [
        _Asked(said.start, said.end, (said.ipa,))
        for said in sounds
        if said.ipa and not said.on_purpose
    ]
    words = [(one.start, one.end) for one in asked]
    for letters in letters_in(line):
        if len(letters.names) > 1 or letters.ending:
            named = to_ipa(letters.phones)
            asked.append(_Asked(letters.start, letters.end, (named,), letters))
    for stammer in stammers(line):
        word = to_ipa(_sounds_of_word(stammer.word.lower()))
        whole = to_ipa((*attempts(stammer.tries), *parse(word)))
        # Not to stammer is no mistake that anybody would record again for.
        asked.append(_Asked(stammer.start, stammer.end, (whole, word), stammer))
    return sorted(
        (
            one
            for one in asked
            if one.on_purpose is None
            or all(one.end <= start or end <= one.start for start, end in words)
        ),
        key=lambda one: one.start,
    )


def _verdict(heard: "Heard", sounds: int, on_purpose: Letters | Stammer | None) -> Verdict:
    share = heard.share
    if isinstance(on_purpose, Stammer):
        if heard.is_alone:
            share = _stammered(heard.text, on_purpose)
    elif isinstance(on_purpose, Letters):
        if on_purpose.ending and heard.text == f"{on_purpose.names}s".upper():
            return Verdict.FAIL  # "Pee ess": the plural was taken for another letter.
    elif heard.spelt_out:
        return Verdict.FAIL
    if sounds < _ENOUGH or share < _ODD:
        return Verdict.PASS
    # A second try leaves the stammer out, which hardly ever goes wrong.
    wrong = _ODD if isinstance(on_purpose, Stammer) else _WRONG
    return Verdict.FAIL if share >= wrong else Verdict.WARN


def _stammered(heard: str, stammer: Stammer) -> float:
    """Return how much is wrong. The word has to come out at last, whatever went before it."""
    words = _WORD.findall(heard.lower())
    if not words:
        return 1.0
    word = _sounds_of_word(stammer.word.lower())
    at_last = _far(_sounds_of_word(words[-1]), word) / len(word)
    tried = [other for other in words[:-1] if other != words[-1]]
    meant = attempts(stammer.tries)
    before = _far(_sounds_of(tried), meant) / len(meant) if tried else 0.0
    return min(max(at_last, before), _far(_sounds_of(words), word) / len(word))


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
    written: str
    """The words of the line that ``text`` stands for: the word, and neighbours it ran into."""
    start: int
    end: int
    """Where ``text`` stands in the transcript."""
    is_alone: bool = False
    """``written`` is the word and nothing else."""
    is_written: bool = False
    """The recogniser wrote just what the line has."""


def heard_as(
    line: str,
    start: int,
    end: int,
    ipa: str,
    transcript: str,
    known: Mapping[int, Phones] = MappingProxyType({}),
) -> Heard:
    """Compare one word of ``line`` with what was heard in its place.

    ``line`` is what the voice was given to say, ``start`` and ``end`` say where the word stands
    in it, and ``ipa`` how it should sound. ``known`` has the sounds of other words of the line, by
    where they begin.
    """
    left = list(_WORD.finditer(line[:start]))
    right = list(_WORD.finditer(line[end:]))
    tokens = list(_WORD.finditer(transcript))
    words = [match[0].lower() for match in tokens]
    lead = _shared([match[0].lower() for match in left], words, from_end=False)
    trail = _shared([match[0].lower() for match in right], words, from_end=True)
    first, last = lead.heard, max(lead.heard, len(words) - trail.heard)
    place = (tokens[first].start(), tokens[last - 1].end()) if first < last else (0, 0)
    stretch = transcript[slice(*place)]
    # Words beside it that were not recognised either belong to what has to be explained.
    begin = left[len(left) - lead.missed].start() if lead.missed else start
    finish = end + (right[trail.missed - 1].end() if trail.missed else 0)
    written = line[begin:finish]
    if _is_written(written, stretch):
        return Heard(stretch, 0.0, 0.0, False, written, *place, is_written=True)

    def beside(words: Sequence[re.Match[str]]) -> Phones:
        sounds = (known.get(w.start()) or _sounds_of_word(w[0].lower()) for w in words)
        return tuple(phone for word in sounds for phone in word)

    after = [match for match in _WORD.finditer(line, end) if match.start() < finish]
    before = [match for match in left if match.start() >= begin]
    whole = (*beside(before), *parse(ipa), *beside(after))
    meant = tuple(phone for phone in whole if phone.symbol != SPACE)
    spoken = to_spoken(stretch) if re.search(r"\d", stretch) else stretch  # 'C80' for C-A-T
    as_words = _far(_sounds_of(_WORD.findall(spoken.lower())), meant)
    as_letters = _far(_sounds_of_transcript(spoken), meant)
    named = _names_letters(line[start:end], stretch) and as_letters >= RIGHT
    if re.search("[AEIOUY]", stretch):
        named = named and as_letters < as_words  # It writes 'IFA' for Aoife.
    wrong = min(as_words, as_letters)
    share = wrong / max(1, len(meant))
    is_alone = not before and not after
    return Heard(stretch, wrong, share, named, written, *place, is_alone=is_alone)


def _far(said: Phones, meant: Phones) -> float:
    return distance(said, meant, mind_stress=False) if said else float(len(meant))


def _is_written(word: str, stretch: str) -> bool:
    """Whether the recogniser wrote the very word. It knows the name, so it knows its sound."""
    if stretch.isupper() and not word.isupper():
        return False  # 'SHH' is how it writes three letters
    same_length = len(_WORD.findall(stretch)) == len(_WORD.findall(word))
    return same_length and plain_letters(stretch) == plain_letters(word)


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
    for match in re.finditer(f"{_SPELT.pattern}|{_LONE_CONSONANT.pattern}", text):
        phones += _sounds_of(_WORD.findall(text[at : match.start()]))
        phones += spelt_out("".join(re.findall("[A-Za-z]", match[0])))
        at = match.end()
    return (*phones, *_sounds_of(_WORD.findall(text[at:])))


def _names_letters(word: str, stretch: str) -> bool:
    """Whether the transcript has letters where the word should be."""
    if word.isupper() and stretch.upper() == word:
        return False
    return bool(_SPELT.search(stretch) or _LONE_CONSONANT.search(stretch))
