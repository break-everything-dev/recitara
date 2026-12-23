"""How an English reader would say a word that nobody told them about.

Readers go by the words they know: after 'Beau-' comes no 'byoo' in 'Beaufort'. So does this. It
counts in the dictionary which sounds stand for which letters after which others, up to six groups
of letters back (a joint n-gram model with Kneser-Ney smoothing), and looks for the likeliest
sounds of the whole word. Of dictionary words that were kept from it, it gets seven in ten
completely right and 93 of 100 sounds.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from recitara.pronunciation.arpabet import Unit, from_units
from recitara.pronunciation.dictionary import Dictionary, english
from recitara.pronunciation.likeness import RIGHT, distance
from recitara.pronunciation.sounds import Phones

_ORDER = 6
_BITS = 10
"""Bits for the number of a group of letters. Six groups fit into one integer."""
_DISCOUNT = 0.75
_BEAM = 20
_HOPELESS = 6.0
"""Beginnings this much less likely than the best one (as a logarithm) are given up."""
_TO_COMPARE = 40
_PLAUSIBLE = 0.15
_END = (1 << _BITS) - 1
_CONTEXT = (1 << (_BITS * (_ORDER - 1))) - 1


@dataclass(frozen=True, slots=True)
class Guess:
    """A way to say a word and how much better it is than the others that come to mind."""

    phones: Phones
    share: float
    """Of the likelihood of all readings, from 0 to 1."""


@dataclass(frozen=True, slots=True)
class _Counts:
    """How often each group follows each context of one length."""

    grams: np.ndarray
    counts: np.ndarray
    contexts: np.ndarray
    totals: np.ndarray
    kinds: np.ndarray
    """How many different groups follow a context."""


class LetterModel:
    """Counts a dictionary once, which takes about a second, and then guesses."""

    def __init__(self, dictionary: Dictionary) -> None:
        self._units = dictionary.units
        self._levels = _counted(dictionary.numbers)
        by_letters: dict[str, list[int]] = defaultdict(list)
        for number, (letters, _) in enumerate(self._units):
            if letters:
                by_letters[letters].append(number)
        self._by_letters = {letters: np.array(them) for letters, them in by_letters.items()}
        self._scores: dict[tuple[int, str], tuple[list[int], list[float]]] = {}

    def guesses(self, word: str, *, most: int = 3, reach: int = _ORDER - 1) -> list[Guess]:
        """Return the likeliest readings of a word of plain lower-case letters, best first.

        ``reach`` is the number of groups looked back at. With two, a word can hardly recognise
        itself, so the result shows what its letters suggest and not what the dictionary says.
        """
        beams: list[dict[tuple[int, tuple[int, ...]], float]] = [{} for _ in range(len(word) + 1)]
        beams[0][0, ()] = 0.0
        seen = (1 << (_BITS * reach)) - 1
        for at in range(len(word)):
            leading = sorted(beams[at].items(), key=lambda item: -item[1])[:_BEAM]
            for (context, path), score in leading:
                if score < leading[0][1] - _HOPELESS:
                    break
                for letters in {word[at : at + 1], word[at : at + 2]}:
                    if letters not in self._by_letters:
                        continue
                    following = beams[at + len(letters)]
                    for number, chance in zip(*self._after(context & seen, letters), strict=True):
                        key = ((context << _BITS | number) & _CONTEXT, (*path, number))
                        following[key] = score + chance
        chances: dict[tuple[str, ...], float] = defaultdict(float)
        paths: dict[tuple[str, ...], tuple[Unit, ...]] = {}
        for (context, path), score in sorted(beams[-1].items(), key=lambda item: -item[1]):
            units = tuple(self._units[number] for number in path)
            sounds = tuple(sign for _, signs in units for sign in signs)
            chances[sounds] += math.exp(score + self._after(context & seen, "")[1][0])
            paths.setdefault(sounds, units)
        whole = sum(chances.values())
        shares: dict[Phones, float] = defaultdict(float)
        for sounds, chance in sorted(chances.items(), key=lambda item: -item[1])[:_TO_COMPARE]:
            if sounds:
                shares[from_units(paths[sounds])] += chance / whole
        best = sorted(shares.items(), key=lambda item: -item[1])[:most]
        return [Guess(phones, share) for phones, share in best]

    def _after(self, context: int, letters: str) -> tuple[list[int], list[float]]:
        """Return the groups with these letters and how likely each is after ``context``."""
        known = self._scores.get((context, letters))
        if known is None:
            numbers = self._by_letters[letters] if letters else np.array([_END])
            chances = np.full(len(numbers), 1 / len(self._units))
            for length, level in enumerate(self._levels):
                shorter = context & ((1 << (_BITS * length)) - 1)
                place = int(np.searchsorted(level.contexts, shorter))
                if place == len(level.contexts) or level.contexts[place] != shorter:
                    break
                keys = (shorter << _BITS) | numbers
                places = np.minimum(np.searchsorted(level.grams, keys), len(level.grams) - 1)
                counts = np.where(level.grams[places] == keys, level.counts[places], 0)
                spared = _DISCOUNT * level.kinds[place] * chances
                chances = (np.maximum(counts - _DISCOUNT, 0) + spared) / level.totals[place]
            known = numbers.tolist(), np.log(chances).tolist()
            self._scores[context, letters] = known
        return known


def _counted(numbers: np.ndarray) -> list[_Counts]:
    """Count groups after contexts of 0 to 5 groups. Shorter ones count different neighbours."""
    ends = np.flatnonzero(numbers == 0)
    starts = np.concatenate([[0], ends[:-1] + 1])
    sequence = np.where(numbers == 0, _END, numbers).astype(np.int64)
    padded = np.insert(sequence, np.repeat(starts, _ORDER - 1), 0)
    grams = np.zeros(len(padded) - _ORDER + 1, dtype=np.int64)
    for back in range(_ORDER):
        grams = (grams << _BITS) | padded[back : len(padded) - _ORDER + 1 + back]
    grams, counts = np.unique(grams[grams & _END != 0], return_counts=True)
    levels = []
    for length in range(_ORDER - 1, -1, -1):
        contexts, begins = np.unique(grams >> _BITS, return_index=True)
        kinds = np.diff(np.append(begins, len(grams)))
        totals = np.add.reduceat(counts, begins)
        levels.append(_Counts(grams, counts, contexts, totals, kinds))
        if length:
            grams, counts = np.unique(grams & ((1 << (_BITS * length)) - 1), return_counts=True)
    return levels[::-1]


@lru_cache(maxsize=1)
def _model() -> LetterModel:
    return LetterModel(english())


@lru_cache(maxsize=8192)
def guess(word: str) -> tuple[Guess, ...]:
    """Return how the letters of ``word`` (a to z) are probably read, best first."""
    return tuple(_model().guesses(word))


@lru_cache(maxsize=8192)
def is_regular(word: str) -> bool:
    """Whether the dictionary says a word the way its letters suggest: 'London', not 'Beauchamp'.

    What the letters suggest every engine finds out by itself.
    """
    suggested = _model().guesses(word, most=2, reach=2)
    return all(
        any(distance(reading, one.phones) < RIGHT for one in suggested if one.share > _PLAUSIBLE)
        for reading in english().readings(word)[:1]
    )
