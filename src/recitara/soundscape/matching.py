"""Decides how well a sound answers a description.

A description and the tags of a sound are both reduced to concepts: "a fearful peal of
thunder" becomes *fearful*, *ring*, *thunder*. A tag counts only if everything in it is
asked for: "door creak" says nothing about a door that slams. The score is the share of the
description, by weight, that the matching tags cover.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache

from recitara.soundscape import vocabulary

THRESHOLD = 0.42
"""Below this share of understanding, silence is the better answer."""

_WEIGHTS = (
    (vocabulary.SOUNDS, 1.0),
    (vocabulary.OBJECTS, 1.0),
    (vocabulary.UNAVAILABLE, 1.0),
    (vocabulary.ACTIONS, 0.7),
    (vocabulary.MATERIALS, 0.5),
    (vocabulary.PLACES, 0.6),
    (vocabulary.MOODS, 0.6),
    (vocabulary.TIMES, 0.4),
    (vocabulary.QUALITIES, 0.2),
)
_QUALITY_WEIGHT = 0.2
_UNKNOWN_WEIGHT = 0.35
_UNKNOWN_LIMIT = 1.0  # flowery prose must not drown the one word that matters

_CONFLICT = 0.25
_UNASKED_SOUND = 0.12
_UNASKED_SHADE = 0.03
_STAND_IN = 0.06  # any bird may answer for a nightingale, but a nightingale does it better


@dataclass(frozen=True, slots=True)
class Match:
    """How a sound answers a description."""

    covered: frozenset[str]
    """The concepts of the description that it answers."""
    coverage: float
    """Their share of the description, by weight. Decides whether the sound will do at all."""
    score: float
    """Coverage less what nobody asked for. Decides between sounds that will do."""


@dataclass(frozen=True, slots=True)
class Tags:
    """The tags of a sound, reduced to concepts."""

    phrases: tuple[frozenset[str], ...]
    heard: frozenset[str]
    """Everything in the first tag, which describes all there is to hear."""

    @classmethod
    def of(cls, tags: Iterable[str]) -> "Tags":
        """Parse tags; the first must describe the whole sound."""
        phrases = tuple(phrase for phrase in map(concepts, tags) if phrase)
        return cls(phrases=phrases, heard=phrases[0] if phrases else frozenset())


@cache
def concepts(text: str) -> frozenset[str]:
    """Reduce plain words to the concepts they stand for. Unknown words stay themselves."""
    rewritten = text.lower().replace("’", "'").replace("_", " ")
    for pattern, replacement in _phrases():
        rewritten = pattern.sub(replacement, rewritten)
    found: set[str] = set()
    for word in re.findall(r"[^\W\d_]+", rewritten.replace("'s", "")):
        found |= _concepts_of(word)
    return frozenset(found)


def match(description: frozenset[str], tags: Tags) -> Match | None:
    """Compare ``tags`` with a description. None means they have nothing in common."""
    covered: set[str] = set()
    for phrase in tags.phrases:
        used = _met_by(phrase, description)
        if used is not None:
            covered |= used
    if not covered or all(weight(concept) <= _QUALITY_WEIGHT for concept in covered):
        return None
    covered |= tags.heard & description
    coverage = total_weight(covered) / total_weight(description)
    asked = description | {wide for c in description for wide in vocabulary.BROADER.get(c, ())}
    unasked = tags.heard - asked
    score = coverage - sum(
        _UNASKED_SOUND if weight(concept) >= 1.0 else _UNASKED_SHADE for concept in unasked
    )
    for one, other in vocabulary.OPPOSITES:
        if (one in tags.heard and other in asked) or (other in tags.heard and one in asked):
            score -= _CONFLICT
    named = frozenset().union(*tags.phrases)
    stand_ins = [c for c in covered - named if c in vocabulary.BROADER]
    score -= _STAND_IN * len(stand_ins)
    return Match(covered=frozenset(covered), coverage=coverage, score=score)


def total_weight(group: Iterable[str]) -> float:
    """Weight of several concepts together; unknown words count only up to a point."""
    known = [concept for concept in group if concept in _weights()]
    unknown = sum(1 for concept in group if concept not in _weights())
    return sum(map(weight, known)) + min(unknown * _UNKNOWN_WEIGHT, _UNKNOWN_LIMIT)


def weight(concept: str) -> float:
    """How much a concept matters."""
    return _weights().get(concept, _UNKNOWN_WEIGHT)


def is_sound(concept: str) -> bool:
    """Whether the concept is something that can be heard by itself."""
    return concept in _sounds()


def _met_by(phrase: frozenset[str], description: frozenset[str]) -> set[str] | None:
    """The concepts of ``description`` that answer ``phrase``, or None if one is missing."""
    used: set[str] = set()
    for wanted in phrase:
        if wanted in description:
            used.add(wanted)
            continue
        narrower = {c for c in description if wanted in vocabulary.BROADER.get(c, ())}
        if not narrower:
            return None
        used |= narrower
    return used


def _concepts_of(word: str) -> frozenset[str]:
    lexicon, ignored = _lexicon(), _ignored()
    if word in ignored:
        return frozenset()
    forms = _forms(word)
    for form in forms:
        if form in lexicon:
            return lexicon[form]
        if form in ignored and len(form) > 3:  # "bees" are not a form of "be"
            return frozenset()
    # An unknown word: cut it down so that at least its own other forms still match it.
    return frozenset((min(forms, key=len).rstrip("e"),)) if len(word) > 2 else frozenset()


def _forms(word: str) -> list[str]:
    """The word and its likely dictionary forms, most faithful first."""
    forms = [word]

    def stem(ending: str, *replacements: str) -> None:
        if word.endswith(ending) and len(word) - len(ending) >= 2:
            forms.extend(word[: -len(ending)] + replacement for replacement in replacements)

    if not word.endswith("ss"):
        stem("s", "")
    stem("ies", "y")
    stem("es", "")
    for ending in ("ing", "ed", "er", "ings"):
        stem(ending, "e", "")
        bare = word[: -len(ending)]
        if word.endswith(ending) and len(bare) > 3 and bare[-1] == bare[-2]:
            forms.append(bare[:-1])
    stem("ily", "y")
    stem("ly", "", "le")
    stem("y", "", "e")
    return forms


@cache
def _lexicon() -> Mapping[str, frozenset[str]]:
    """Every known word with the concepts it stands for. A few words belong to two groups."""
    lexicon: dict[str, set[str]] = {}
    for table, _ in _WEIGHTS:
        for group in _groups(table):
            for word in group:
                lexicon.setdefault(word, set()).add(group[0])
    return {word: frozenset(names) for word, names in lexicon.items()}


@cache
def _weights() -> Mapping[str, float]:
    weights: dict[str, float] = {}
    for table, value in _WEIGHTS:
        for group in _groups(table):
            weights.setdefault(group[0], value)
    return weights


@cache
def _sounds() -> frozenset[str]:
    return frozenset(group[0] for group in _groups(vocabulary.SOUNDS))


@cache
def _ignored() -> frozenset[str]:
    return frozenset(vocabulary.IGNORED.split())


@cache
def _phrases() -> tuple[tuple[re.Pattern[str], str], ...]:
    return tuple((re.compile(pattern), text) for pattern, text in vocabulary.PHRASES)


def _groups(table: str) -> list[list[str]]:
    return [line.split() for line in table.strip().splitlines()]
