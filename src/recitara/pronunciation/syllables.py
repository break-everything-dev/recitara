"""Where one syllable ends and the next begins, and whether a mouth can say it at all."""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass

from recitara.pronunciation.sounds import Phone

_ONSETS = frozenset(
    tuple(cluster.split())
    for cluster in [
        "p l",
        "p r",
        "p j",
        "b l",
        "b r",
        "b j",
        "t r",
        "t w",
        "t j",
        "d r",
        "d w",
        "d j",
        "k l",
        "k r",
        "k w",
        "k j",
        "ɡ l",
        "ɡ r",
        "ɡ w",
        "ɡ j",
        "f l",
        "f r",
        "f j",
        "v j",
        "θ r",
        "θ w",
        "ʃ r",
        "ʃ l",
        "ʃ m",
        "ʃ n",
        "ʃ t",
        "ʃ v",
        "ʃ w",
        "s p",
        "s t",
        "s k",
        "s m",
        "s n",
        "s l",
        "s w",
        "s f",
        "s j",
        "s p l",
        "s p r",
        "s p j",
        "s t r",
        "s t j",
        "s k r",
        "s k w",
        "s k l",
        "s k j",
        "m j",
        "n j",
        "h j",
        "l j",
        "z w",
        "z l",
        "t s",
        "v l",
        "v r",
        "ʒ w",
        "p w",
        "b w",
        "m w",
        "n w",
        "ʃ t r",
    ]
)
"""What English readers say at the beginning of a syllable, common borrowings included."""
_LOUDNESS = {
    **dict.fromkeys(("p", "b", "t", "d", "k", "ɡ", "tʃ", "dʒ"), 1),
    **dict.fromkeys(("f", "v", "θ", "ð", "s", "z", "ʃ", "ʒ", "x", "h"), 2),
    **dict.fromkeys(("m", "n", "ŋ"), 3),
    **dict.fromkeys(("l",), 4),
    **dict.fromkeys(("r",), 5),
    **dict.fromkeys(("w", "j"), 6),
}
"""How open the mouth is. Consonants after the vowel must close it step by step."""
_TAILS = frozenset(("s", "z", "t", "d", "θ"))
"""Endings that may follow anything: 'sixths', 'glimpsed'."""


@dataclass(frozen=True, slots=True)
class Syllable:
    """A vowel with the consonants around it."""

    phones: tuple[Phone, ...]

    @property
    def stress(self) -> int:
        """The stress of its vowel."""
        return max((phone.stress for phone in self.phones), default=0)

    @property
    def vowel(self) -> int:
        """The position of its vowel, or -1 if it has none, like 'Shh'."""
        return next((i for i, phone in enumerate(self.phones) if phone.is_vowel), -1)


def syllables(word: Sequence[Phone]) -> list[Syllable]:
    """Divide one word, giving each vowel as many of the consonants before it as can be said."""
    vowels = [index for index, phone in enumerate(word) if phone.is_vowel]
    if not vowels:
        return [Syllable(tuple(word))]
    starts = [0]
    for before, vowel in itertools.pairwise(vowels):
        between = [phone.symbol for phone in word[before + 1 : vowel]]
        starts.append(vowel - _onset_length(between, stressed_before=word[before].stress > 0))
    return [
        Syllable(tuple(word[start:end]))
        for start, end in zip(starts, [*starts[1:], len(word)], strict=True)
    ]


def _onset_length(between: Sequence[str], *, stressed_before: bool) -> int:
    """How many of the consonants between two vowels open the second syllable."""
    if between[:1] == ["r"] and len(between) > 1:
        return min(len(between) - 1, _longest_onset(between[1:]))
    length = _longest_onset(between)
    if length == len(between) > 1 and stressed_before and between[0] == "s":
        return length - 1  # 'mis-ter', not 'mi-ster'
    return length


def _longest_onset(consonants: Sequence[str]) -> int:
    for length in range(len(consonants), 1, -1):
        if tuple(consonants[-length:]) in _ONSETS:
            return length
    return 1 if consonants and consonants[-1] != "ŋ" else 0


def can_begin(consonants: Sequence[str]) -> bool:
    """Whether a syllable can begin like this."""
    return len(consonants) == 0 or _longest_onset(consonants) == len(consonants)


def can_end(consonants: Sequence[str]) -> bool:
    """Whether a syllable can end like this."""
    rest = list(consonants)
    while len(rest) > 1 and rest[-1] in _TAILS:
        rest.pop()
    if any(sound in ("h", "w", "j") for sound in rest):
        return False
    levels = [_LOUDNESS[sound] for sound in rest]
    return all(a > b or (a == b == 1) for a, b in itertools.pairwise(levels))
