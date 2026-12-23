"""What the phoneme stage of an engine makes of a word, in our own phonetic script."""

import re
from collections.abc import Mapping, Sequence

from recitara.pronunciation.notations import from_arpabet
from recitara.pronunciation.sounds import is_readable, parse, to_ipa

_SWITCHES = re.compile(r"\([^)]*\)")
"""eSpeak notes in parentheses when it takes a word for a foreign one."""


def from_espeak(readings: Mapping[str, str]) -> dict[str, str]:
    """Tidy what eSpeak NG prints. Words of which nothing is left are left out."""
    plain = {
        word: re.sub(r"[^\w\sˈˌː\u0303]|_", "", _SWITCHES.sub("", said))
        for word, said in readings.items()
    }
    return {word: to_ipa(parse(said)) for word, said in plain.items() if is_readable(said)}


def from_flite(words: Sequence[str], printed: str) -> dict[str, str]:
    """Take apart what Flite prints for a list of words with a pause after each."""
    said = [part.split() for part in printed.split("pau") if part.strip()]
    if len(said) != len(words):
        return {}  # It has made several of one, and nobody can tell which.
    readings = {word: from_arpabet(names) for word, names in zip(words, said, strict=True)}
    return {word: to_ipa(parse(ipa)) for word, ipa in readings.items() if is_readable(ipa)}
