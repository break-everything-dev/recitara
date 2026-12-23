"""The permanent test set: see ``docs/pronunciation.md``."""

import csv
from pathlib import Path
from typing import Any

from recitara.pronunciation.initials import spelt_out
from recitara.pronunciation.sounds import Phones, to_ipa
from recitara.pronunciation.suggesting import plain_letters

DATA = Path(__file__).parents[2] / "data" / "pronunciation"


def rows(name: str) -> list[dict[str, Any]]:
    """Read one of the tables."""
    with (DATA / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))


WORDS = rows("words.tsv")
READINGS = rows("readings.tsv")


def names_letters(word: str, said: Phones) -> bool:
    """Whether ``said`` begins with the names of the consonants that ``word`` begins with."""
    letters = plain_letters(word)
    opening = letters[: next((i for i, c in enumerate(letters) if c in "aeiouy"), len(letters))]
    if len(opening) < 2 and len(letters) > 1:
        return False
    ipa = to_ipa(said).translate(dict.fromkeys(map(ord, "ˈˌ ")))
    first = to_ipa(spelt_out(opening[:1] or letters[:1])).translate({ord("ˈ"): None})
    return ipa.startswith(first)
