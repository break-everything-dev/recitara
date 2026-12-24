"""People who stammer: “W-w-what?” is said with the sounds of the letters, not with their names."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from recitara.speechtext.rules import vocabulary

_STAMMER = re.compile(
    r"(?<![\w-])(?<!\w['’])(?P<tries>(?:[A-Za-z]{1,3}-){1,8})(?P<word>[A-Za-z][a-z’']+)(?![\w-])"
)
_NOT_STAMMERED = vocabulary("day hour time shaped bend hook")
"""D-Day, H-hour, S-shaped."""
_VOICED_TH = vocabulary(
    "that the this they them then there than those these their theirs though thou thee thy thus "
    "that's they're there's they'll they've they'd"
)
_VOWELS = set("aeiouy")
_ONSETS = {
    "c": "kuh",
    "q": "kwuh",
    "qu": "kwuh",
    "kn": "nuh",
    "wr": "ruh",
    "ph": "fuh",
    "wh": "wuh",
}


@dataclass(frozen=True, slots=True)
class Stammer:
    """A word that somebody gets stuck on."""

    start: int
    end: int
    tries: str
    """How the beginnings sound, in plain letters: 'wuh-wuh'."""
    word: str
    """What they are trying to say."""


def stammers(text: str) -> Iterator[Stammer]:
    """Find “W-w-what?” and the like. How it sounds is for the voices, see ``pronunciation``."""
    for match in _STAMMER.finditer(text):
        if tries := _tries(match):
            word = match["word"]
            plain = word.lower().replace("’", "'")
            said = "-".join(_sound(beginning, plain) for beginning in tries)
            yield Stammer(match.start(), match.end(), said, word)


def fluent(text: str) -> str:
    """Take the stammering out. No recogniser writes it down the same way twice."""
    return _STAMMER.sub(lambda match: match["word"] if _tries(match) else match[0], text)


def _tries(match: re.Match[str]) -> list[str]:
    """The beginnings of the word that somebody got stuck on, if that is what they are."""
    word = match["word"].lower()
    tries = match["tries"].lower().split("-")[:-1]
    stammered = word not in _NOT_STAMMERED and all(_begins(tried, word) for tried in tries)
    return tries if stammered else []


def _begins(beginning: str, word: str) -> bool:
    """Whether somebody who cannot get beyond ``beginning`` may be trying to say ``word``.

    "Kr-r-rang" gets on a little each time.
    """
    if (beginning != "y" and set(beginning) & _VOWELS) or not set(word) & _VOWELS:
        return False  # "I-it": the name of a vowel is as good as its sound. "Hm-hm" is a noise.
    return word.startswith(beginning) or beginning.endswith(word[0])


def _sound(beginning: str, word: str) -> str:
    if beginning == "th" and word in _VOICED_TH:
        return "the"
    if beginning == "c" and word[1:2] in ("e", "i", "y"):
        return "suh"
    if beginning in ("s", "t", "c", "p", "w") and word[1:2] == "h":
        beginning += "h"  # Nobody who means "she" begins with the s of "see".
        return _sound(beginning, word)
    return _ONSETS.get(beginning) or f"{beginning}uh"
