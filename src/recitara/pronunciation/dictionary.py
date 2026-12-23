"""What a pronunciation dictionary of 100,000 words says.

The data comes from the CMU Pronouncing Dictionary; ``scripts/build_pronunciation_data.py`` made
the file.
"""

import json
import lzma
from collections.abc import Mapping, Sequence
from functools import lru_cache
from importlib.resources import files

import numpy as np

from recitara.pronunciation.arpabet import Unit, from_units
from recitara.pronunciation.sounds import Phones, parse


class Dictionary:
    """The words, each as groups of letters with the sounds they stand for."""

    def __init__(
        self, units: list[Unit], numbers: np.ndarray, odd: Mapping[str, Sequence[tuple[str, ...]]]
    ) -> None:
        self.units = units
        """The groups, by number. The first one is the end of a word."""
        self.numbers = numbers
        """All words one after the other, as numbers of groups."""
        self._odd = odd
        self._places: dict[str, list[int]] = {}
        letters = [unit[0] for unit in units]
        start = 0
        ends = np.flatnonzero(numbers == 0).tolist()
        listed = numbers.tolist()
        for end in ends:
            word = "".join(letters[number] for number in listed[start:end])
            self._places.setdefault(word, []).append(start)
            start = end + 1

    def __contains__(self, word: str) -> bool:
        return word in self._places or word in self._odd or word in _corrections()

    def is_corrected(self, word: str) -> bool:
        """Whether the word is one of the few that the dictionary has wrong."""
        return word in _corrections()

    def readings(self, word: str) -> tuple[Phones, ...]:
        """Return the ways to say a word that is in the dictionary itself."""
        if correct := _corrections().get(word):
            return (correct,)
        found = []
        for start in self._places.get(word, ()):
            end = start + int(np.argmin(self.numbers[start:] != 0))
            found.append(from_units([self.units[n] for n in self.numbers[start:end].tolist()]))
        found += [from_units([("a", sounds)]) for sounds in self._odd.get(word, ())]
        return tuple(dict.fromkeys(found))


@lru_cache(maxsize=1)
def _corrections() -> dict[str, Phones]:
    text = (files("recitara.pronunciation") / "data" / "corrections.txt").read_text("utf-8")
    pairs = (line.split(maxsplit=1) for line in text.splitlines() if not line.startswith("#"))
    return {word: parse(ipa) for word, ipa in pairs}


@lru_cache(maxsize=1)
def english() -> Dictionary:
    """Load the dictionary, once."""
    packed = (files("recitara.pronunciation") / "data" / "english.xz").read_bytes()
    data = lzma.decompress(packed)
    size = int.from_bytes(data[:4], "little")
    header = json.loads(data[4 : 4 + size])
    groups = [(letters, tuple(sounds.split())) for letters, sounds in header["groups"]]
    odd: dict[str, list[tuple[str, ...]]] = {}
    for word, sounds in header["odd"]:
        odd.setdefault(word, []).append(tuple(sounds.split()))
    return Dictionary([("", ()), *groups], np.frombuffer(data[4 + size :], dtype="<u2"), odd)
