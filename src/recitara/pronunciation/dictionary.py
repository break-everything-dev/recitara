"""What a pronunciation dictionary of 100,000 words says.

The data comes from the CMU Pronouncing Dictionary; ``scripts/build_pronunciation_data.py`` made
the file.
"""

import json
import lzma
from collections.abc import Iterator
from functools import lru_cache
from importlib.resources import files

import numpy as np

from recitara.pronunciation.arpabet import Unit, from_units
from recitara.pronunciation.sounds import Phones

class Dictionary:
    """The words, each as groups of letters with the sounds they stand for."""

    def __init__(self, units: list[Unit], numbers: np.ndarray) -> None:
        self.units = units
        """The groups, by number. The first one is the end of a word."""
        self.numbers = numbers
        """All words one after the other, as numbers of groups."""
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
        return word in self._places

    def __iter__(self) -> Iterator[str]:
        return iter(self._places)

    def readings(self, word: str) -> tuple[Phones, ...]:
        """Return the ways to say a word that is in the dictionary itself."""
        found = []
        for start in self._places.get(word, ()):
            end = start + int(np.argmin(self.numbers[start:] != 0))
            found.append(from_units([self.units[n] for n in self.numbers[start:end].tolist()]))
        return tuple(dict.fromkeys(found))


@lru_cache(maxsize=1)
def english() -> Dictionary:
    """Load the dictionary, once."""
    packed = (files("recitara.pronunciation") / "data" / "english.xz").read_bytes()
    data = lzma.decompress(packed)
    size = int.from_bytes(data[:4], "little")
    table = [(letters, tuple(sounds.split())) for letters, sounds in json.loads(data[4 : 4 + size])]
    return Dictionary([("", ()), *table], np.frombuffer(data[4 + size :], dtype="<u2"))
