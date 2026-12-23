"""Which spellings no English reader, and no engine built for English, has a rule for.

A regular name such as 'Wemmick' is read well by any engine. 'Vvedensky' and 'Tlaloc' are not:
finding no way to begin, engines name the first letters. Those words must not be left to them.
"""

import re
import unicodedata
from functools import lru_cache
from importlib.resources import files

from recitara.pronunciation.suggesting import plain_letters

_CONSONANTS = "bcdfghjklmnpqrstvwxz"
_BEGINNING = re.compile(rf"^[{_CONSONANTS}]*")
_ENDING = re.compile(rf"[{_CONSONANTS}]*$")
_CROWDED = re.compile(rf"[{_CONSONANTS}]{{5,}}")
_CAPITAL_INSIDE = re.compile(r"(?<!\bMc)(?<!\bMac)(?<=[a-z])[A-Z]")
_SCOTTISH = re.compile(r"^Ma?c(?=[A-Z])")
_PREFIXED = re.compile(r"^(?:[OoDdLlNn]|Mac?|th|qu|jus|ent?r)['’ʼ]")
_HARMLESS_ACCENTS = frozenset("éèêàâôûîçëïáíóúñ")


def is_odd(word: str) -> bool:
    """Whether the spelling of ``word`` follows no English pattern."""
    letters = plain_letters(_SCOTTISH.sub("", word))
    if not re.search("[aeiouy]", letters) or _CROWDED.search(letters):
        return True
    if _is_new(_BEGINNING, letters, _beginnings()) or _is_new(_ENDING, letters, _endings()):
        return True
    if re.search("q(?!u)", letters):
        return True
    if _CAPITAL_INSIDE.search(word) and not word.isupper():
        return True
    if re.search(r"\w['’ʼ]\w", word) and not _PREFIXED.match(word) and word[:1].isupper():
        return True
    lowered = unicodedata.normalize("NFC", word).lower()
    return any(not letter.isascii() and letter not in _HARMLESS_ACCENTS for letter in lowered
               if letter.isalpha())  # fmt: skip


def _is_new(place: re.Pattern[str], letters: str, usual: frozenset[str]) -> bool:
    """Whether several consonants stand at one end of a word that no ordinary word has there."""
    match = place.search(letters)
    return match is not None and len(match[0]) > 1 and match[0] not in usual


@lru_cache(maxsize=1)
def _usual() -> tuple[str, ...]:
    folder = files("recitara.pronunciation") / "data"
    return tuple(
        word
        for name in ("common.txt", "names.txt")
        for word in (folder / name).read_text(encoding="utf-8").split()
    )


@lru_cache(maxsize=1)
def _beginnings() -> frozenset[str]:
    return frozenset(match[0] for word in _usual() if (match := _BEGINNING.match(word)))


@lru_cache(maxsize=1)
def _endings() -> frozenset[str]:
    return frozenset(match[0] for word in _usual() if (match := _ENDING.search(word)))
