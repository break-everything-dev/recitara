"""Chooses the binding of a book that has no cover of its own."""

import math
import re
from dataclasses import dataclass

from recitara.desktop.model.colour import Colour, colour


@dataclass(frozen=True)
class Cloth:
    """Book cloth, and the second colour that is printed on it."""

    name: str
    ground: Colour
    second: Colour


def _cloth(name: str, ground: str, second: str) -> Cloth:
    return Cloth(name, colour(ground), colour(second))


CLOTHS = (
    _cloth("bottle", "#1f4d3f", "#e8b84a"),
    _cloth("tobacco", "#5c3d1e", "#9fd0c0"),
    _cloth("prussian", "#1f3b66", "#f2c14e"),
    _cloth("oxblood", "#6e2233", "#f3b7a4"),
    _cloth("petrol", "#17505c", "#f29f7c"),
    _cloth("aubergine", "#4a2a55", "#f0a58f"),
    _cloth("moss", "#45501f", "#f1d28a"),
    _cloth("slate", "#39405a", "#f0b0b8"),
)
"""Every ground carries white text at 7:1 or better."""

NO_BOOK = CLOTHS[-1]
"""What pages are bound in that are not about one book."""


@dataclass(frozen=True)
class Mark:
    """A punctuation mark on a cover: its size, and its shift from the bottom right corner.

    All in per cent of the width of the cover.
    """

    mark: str
    size: int
    right: int
    bottom: int


MARKS = (
    Mark("“", 165, -10, -94),
    Mark("?", 105, 7, 2),
    Mark(";", 100, 14, 20),
    Mark("*", 170, -6, -52),
    Mark("&", 104, -9, 0),
    Mark(",", 190, 1, 30),
    Mark("”", 165, -10, -99),
    Mark(":", 112, 13, 2),
)
"""Punctuation is how print tells a reader what to do with their voice, so covers show it."""


@dataclass(frozen=True)
class Binding:
    """How a book without a cover looks."""

    cloth: Cloth
    mark: Mark


_WORD = 0xFFFFFFFF


def binding_for(title: str) -> Binding:
    """Return the binding for a title: the same on every machine and in every version."""
    # FNV-1a, with a final stir so that the low digits depend on every letter.
    value = 2166136261
    for letter in title.lower():
        # The first half of a letter beyond the 16-bit range, as JavaScript counted them.
        code = ord(letter)
        unit = code if code < 0x10000 else 0xD800 + ((code - 0x10000) >> 10)
        value = ((value ^ unit) * 16777619) & _WORD
    value = ((value ^ (value >> 15)) * 2246822507) & _WORD
    value ^= value >> 13
    return Binding(CLOTHS[value % len(CLOTHS)], MARKS[(value >> 9) % len(MARKS)])


def title_size(title: str) -> float:
    """Return the largest size, in per cent of the cover's width, at which a title still fits.

    The longest word stands on one line, and all lines in the upper half.
    """
    longest = max((len(word) for word in re.split(r"[\s-]+", title)), default=0)
    return min(16.0, 128 / max(1, longest), math.sqrt(8600 / max(1, len(title))))


def split_title(title: str) -> tuple[str, str]:
    """Split "Frankenstein; Or, The Modern Prometheus" into a title and a subtitle."""
    match = re.match(r"(.{3,60}?)(?:;\s*|:\s+)(.+)$", title)
    return (match[1], match[2]) if match else (title, "")
