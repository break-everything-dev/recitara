"""Builds ``src/recitara/pronunciation/data/english.xz`` from the CMU Pronouncing Dictionary.

    uv run python scripts/build_pronunciation_data.py

Every entry is stored as groups of letters with their sounds: c-K, h-, r-R, i-IH1, s-S. That one
form serves twice. Read across, it is the dictionary. Counted, it is what the guesses about
unknown words rest on: which sounds a letter has after which others.

The groups are found by expectation maximisation: all ways to lay the letters of a word against
its sounds count as much as they are likely, and what is likely is counted again from that. It
takes about five minutes and needs the network once. The dictionary is under a BSD-style licence,
which is kept beside the data.
"""

import argparse
import json
import lzma
import math
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

import httpx
import numpy as np

SOURCE = "https://raw.githubusercontent.com/cmusphinx/cmudict/master"
TARGET = Path(__file__).parents[1] / "src/recitara/pronunciation/data"

Entry = tuple[str, tuple[str, ...]]
Unit = tuple[str, tuple[str, ...]]

SHAPES = ((1, 1), (1, 0), (1, 2), (2, 1))
"""Letters and sounds in one group. 'x' has two sounds, 'sh' one and a silent letter none."""
LIKELY_AT_FIRST = {(1, 1): 1.0, (1, 0): 0.2, (1, 2): 0.02, (2, 1): 0.2}
SAMPLE = 30_000
ROUNDS = 7
RAREST = 4
"""Groups seen less often, as in 'Worcester' and 'colonel', teach nothing about other words. Their
words are kept as they are and not counted."""


def main() -> None:
    """Download, align, write."""
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--dictionary", type=Path, help="a copy of cmudict.dict")
    arguments.add_argument("--texts", type=Path, help="count common words in these books instead")
    options = arguments.parse_args()
    if options.texts:
        count_common_words(options.texts)
        return
    given = options.dictionary
    text = given.read_text(encoding="utf-8") if given else fetched("cmudict.dict")
    entries = sorted(set(read(text)))
    chances = learnt([(word, plain(sounds)) for word, sounds in entries])
    aligned = [units for entry in entries if (units := aligned_with(entry, chances))]
    counts = Counter(unit for units in aligned for unit in units)
    kept = [units for units in aligned if all(counts[unit] >= RAREST for unit in units)]
    there = {(letters_of(units), sounds_of(units)) for units in kept}
    odd = [entry for entry in entries if entry not in there]
    TARGET.mkdir(exist_ok=True)
    (TARGET / "english.xz").write_bytes(packed(kept, odd))
    if not given:
        (TARGET / "LICENSE-CMUdict.txt").write_text(fetched("LICENSE"), encoding="utf-8")
    size = (TARGET / "english.xz").stat().st_size
    print(f"{len(kept)} regular and {len(odd)} odd entries, {size} bytes")


def count_common_words(folder: Path) -> None:
    """Write the words, and the names, that many Gutenberg books of a folder have in common.

    A word counts if five books have it in small letters, a name if two have it with a capital in
    the middle of a sentence.
    """
    small: Counter[str] = Counter()
    capital: Counter[str] = Counter()
    for book in sorted(folder.rglob("*.txt")):
        text = book.read_text(encoding="utf-8", errors="ignore")
        if "*** START" not in text:
            continue  # not a book of Project Gutenberg
        text = text[text.find("*** START") : text.find("*** END")]
        small.update(set(re.findall(r"(?<![\w'’])[a-z]+(?![\w'’])", text)))
        capital.update(set(re.findall(r"(?<=[a-z,] )[A-Z][a-z]+", text)))
    words = {word for word, books in small.items() if books >= 5}
    names = {name.lower() for name, books in capital.items() if books >= 2 and len(name) > 2}
    for file, found in (("common.txt", words), ("names.txt", names - words)):
        (TARGET / file).write_text("\n".join(sorted(found)), encoding="utf-8")
        print(f"{len(found)} in {file}")


def fetched(name: str) -> str:
    """Download one file of the dictionary."""
    return httpx.get(f"{SOURCE}/{name}", follow_redirects=True).raise_for_status().text


def read(text: str) -> Iterable[Entry]:
    """Yield words made of letters, with each of their pronunciations."""
    for line in text.splitlines():
        word, *sounds = line.split("#")[0].split()
        word = re.sub(r"\(\d+\)$", "", word)
        if re.fullmatch("[a-z]+", word):
            yield word, tuple(sounds)


def plain(sounds: tuple[str, ...]) -> tuple[str, ...]:
    """Drop the stress, which the letters do not show."""
    return tuple(sound.rstrip("012") for sound in sounds)


def learnt(entries: list[Entry]) -> dict[Unit, float]:
    """Find out how likely each group is, from a sample."""
    sample = random.Random(5).sample(entries, min(SAMPLE, len(entries)))
    counts: Counter[Unit] = Counter()
    for word, sounds in sample:
        for i in range(len(word)):
            for j in range(len(sounds) + 1):
                if abs(i / len(word) - j / len(sounds)) < 0.3:
                    counts.update(unit for _, _, unit in steps(word, sounds, i, j))
    total = counts.total()
    chances = {
        unit: count / total * LIKELY_AT_FIRST[len(unit[0]), len(unit[1])]
        for unit, count in counts.items()
    }
    for number in range(ROUNDS):
        expected: defaultdict[Unit, float] = defaultdict(float)
        for word, sounds in sample:
            weigh(word, sounds, chances, expected)
        whole = sum(expected.values())
        chances = {unit: count / whole for unit, count in expected.items() if count > 0.05}
        print(f"round {number + 1}: {len(chances)} groups", flush=True)
    return chances


def steps(word: str, sounds: tuple[str, ...], i: int, j: int) -> Iterable[tuple[int, int, Unit]]:
    """Yield every group that can come next, and where it leads."""
    for letters, count in SHAPES:
        if i + letters <= len(word) and j + count <= len(sounds):
            yield i + letters, j + count, (word[i : i + letters], sounds[j : j + count])


def weigh(
    word: str, sounds: tuple[str, ...], chances: dict[Unit, float], into: defaultdict[Unit, float]
) -> None:
    """Add to ``into`` how often each group is expected in this word (forward, backward)."""
    n, m = len(word), len(sounds)
    before = [[0.0] * (m + 1) for _ in range(n + 1)]
    after = [[0.0] * (m + 1) for _ in range(n + 1)]
    before[0][0] = after[n][m] = 1.0
    for i in range(n):
        for j in range(m + 1):
            if before[i][j]:
                for x, y, unit in steps(word, sounds, i, j):
                    before[x][y] += before[i][j] * chances.get(unit, 0.0)
    if not before[n][m]:
        return
    for i in range(n - 1, -1, -1):
        for j in range(m, -1, -1):
            for x, y, unit in steps(word, sounds, i, j):
                share = chances.get(unit, 0.0) * after[x][y]
                after[i][j] += share
                if share and before[i][j]:
                    into[unit] += before[i][j] * share / before[n][m]


def aligned_with(entry: Entry, chances: dict[Unit, float]) -> tuple[Unit, ...]:
    """Return the likeliest groups of a word, with the stress put back; empty if there are none."""
    word, sounds = entry
    bare = plain(sounds)
    best: dict[tuple[int, int], tuple[float, tuple[int, int], Unit]] = {}
    scores = {(0, 0): 0.0}
    for i in range(len(word)):
        for j in range(len(sounds) + 1):
            if (i, j) not in scores:
                continue
            for x, y, unit in steps(word, bare, i, j):
                if unit in chances:
                    score = scores[i, j] + math.log(chances[unit])
                    if score > scores.get((x, y), -math.inf):
                        scores[x, y] = score
                        best[x, y] = (score, (i, j), unit)
    place = (len(word), len(sounds))
    if place not in best:
        return ()
    units: list[Unit] = []
    while place != (0, 0):
        _, origin, (letters, _) = best[place]
        units.append((letters, sounds[origin[1] : place[1]]))
        place = origin
    return tuple(reversed(units))


def letters_of(units: tuple[Unit, ...]) -> str:
    """Return the word."""
    return "".join(letters for letters, _ in units)


def sounds_of(units: tuple[Unit, ...]) -> tuple[str, ...]:
    """Return its pronunciation."""
    return tuple(sound for _, sounds in units for sound in sounds)


def packed(entries: list[tuple[Unit, ...]], odd: list[Entry]) -> bytes:
    """Write the groups as a table and every word as their numbers, with a 0 at its end."""
    counts = Counter(unit for units in entries for unit in units)
    table = sorted(counts, key=lambda unit: (-counts[unit], unit))
    number = {unit: index for index, unit in enumerate(table, start=1)}
    ordered = sorted(entries, key=lambda units: (letters_of(units), units))
    numbers = [value for units in ordered for value in (*(number[unit] for unit in units), 0)]
    header = json.dumps(
        {
            "groups": [[letters, " ".join(sounds)] for letters, sounds in table],
            "odd": [[word, " ".join(sounds)] for word, sounds in odd],
        }
    ).encode()
    body = np.array(numbers, dtype="<u2").tobytes()
    data = len(header).to_bytes(4, "little") + header + body
    return lzma.compress(data, preset=9 | lzma.PRESET_EXTREME)


if __name__ == "__main__":
    main()
