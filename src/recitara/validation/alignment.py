"""Lines up what was heard with what is written."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum, auto

from recitara.validation.phonetics import similarity

ALIKE = 0.75
"""Sounds this similar are the same word, misspelt by the recogniser. Real mishearings of
names score above it; of two random words in a book fewer than one pair in 300 does."""

_LONGEST_GROUP = 4
_HOPELESS = 150
"""Blocks with more word pairs than this are not misspellings; do not look for groups."""


class Fit(Enum):
    """How a stretch of the page relates to a stretch of the transcript."""

    SAME = auto()
    ALIKE = auto()
    DIFFERENT = auto()
    MISSING = auto()
    EXTRA = auto()


@dataclass(frozen=True, slots=True)
class Step:
    """One pairing. ``at`` is the index of its first word on the page."""

    fit: Fit
    at: int
    expected: tuple[str, ...]
    heard: tuple[str, ...]


def align(expected: Sequence[str], heard: Sequence[str]) -> list[Step]:
    """Return the cheapest way to turn one list of words into the other.

    First only identical words are paired, which is quick. What is left between them is
    then examined for words that merely sound alike, also across word boundaries: 'half
    way' and 'halfway', 'Eleanore de' and 'Elaine or dick'.
    """
    steps: list[Step] = []
    e = h = 0
    for next_e, next_h in [*_identical(expected, heard), (len(expected), len(heard))]:
        steps += _resolve(tuple(expected[e:next_e]), tuple(heard[h:next_h]), e)
        if next_e < len(expected):
            steps.append(Step(Fit.SAME, next_e, (expected[next_e],), (heard[next_h],)))
        e, h = next_e + 1, next_h + 1
    return steps


def _identical(expected: Sequence[str], heard: Sequence[str]) -> list[tuple[int, int]]:
    """Return the longest common subsequence, preferring unbroken runs."""
    rows, columns = len(expected), len(heard)
    best = [[0.0] * (columns + 1) for _ in range(rows + 1)]
    for e in range(rows - 1, -1, -1):
        for h in range(columns - 1, -1, -1):
            best[e][h] = max(best[e + 1][h], best[e][h + 1])
            if expected[e] == heard[h]:
                follows = e + 1 < rows and h + 1 < columns and expected[e + 1] == heard[h + 1]
                best[e][h] = max(best[e][h], best[e + 1][h + 1] + 1 + 0.01 * follows)
    pairs = []
    e = h = 0
    while e < rows and h < columns:
        follows = e + 1 < rows and h + 1 < columns and expected[e + 1] == heard[h + 1]
        if expected[e] == heard[h] and best[e][h] == best[e + 1][h + 1] + 1 + 0.01 * follows:
            pairs.append((e, h))
            e, h = e + 1, h + 1
        elif best[e + 1][h] >= best[e][h + 1]:
            e += 1
        else:
            h += 1
    return pairs


def _resolve(expected: tuple[str, ...], heard: tuple[str, ...], offset: int) -> list[Step]:
    """Pair the words of a block that has no identical words, tolerating misspellings."""
    rows, columns = len(expected), len(heard)
    longest = _LONGEST_GROUP if rows * columns <= _HOPELESS else 1
    cost = [[0.0] * (columns + 1) for _ in range(rows + 1)]
    taken = [[(0, 0)] * (columns + 1) for _ in range(rows + 1)]
    for e in range(rows, -1, -1):
        for h in range(columns, -1, -1):
            if e == rows and h == columns:
                continue
            options = []
            if e < rows:
                options.append((1 + cost[e + 1][h], (1, 0)))
            if h < columns:
                options.append((1 + cost[e][h + 1], (0, 1)))
            for m in range(1, min(longest, rows - e) + 1):
                for n in range(1, min(longest, columns - h) + 1):
                    price = _price(expected[e : e + m], heard[h : h + n])
                    if price is not None:
                        options.append((price + cost[e + m][h + n], (m, n)))
            cost[e][h], taken[e][h] = min(options)
    steps = []
    e = h = 0
    while e < rows or h < columns:
        m, n = taken[e][h]
        steps.append(_step(expected[e : e + m], heard[h : h + n], offset + e))
        e, h = e + m, h + n
    return steps


def _price(expected: tuple[str, ...], heard: tuple[str, ...]) -> float | None:
    alike = similarity("".join(expected), "".join(heard))
    if alike >= ALIKE:
        return (1 - alike) * max(len(expected), len(heard)) + 0.1 * (len(expected) + len(heard) - 2)
    return 1.5 - 0.5 * alike if len(expected) == len(heard) == 1 else None


def _step(expected: tuple[str, ...], heard: tuple[str, ...], at: int) -> Step:
    if not heard:
        fit = Fit.MISSING
    elif not expected:
        fit = Fit.EXTRA
    elif similarity("".join(expected), "".join(heard)) >= ALIKE:
        fit = Fit.ALIKE
    else:
        fit = Fit.DIFFERENT
    return Step(fit, at, expected, heard)
