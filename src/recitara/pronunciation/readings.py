"""Words with one spelling and two readings: 'read', 'lead', 'wind', 'tear', 'bow'.

Engines choose by the kind of word at best. 'He read the letter' and 'the roof was of lead' go
wrong with all of them. The words next to it often settle the matter: ``data/readings.toml`` says
how. Where they do not, the place is reported as open, for somebody who understands the sentence.
"""

import re
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

_AT = "@"
_ADVERB = (
    r"(?:\w+ly |not |never |ever |always |once |already |often |just |all |since |also |"
    r"even |then )*"
)
_SHORT = {
    "{do}": r"(?:\b(?:to|will|shall|can|could|would|should|must|may|might|did|didn't|don't|do|does|"
    r"doesn't|cannot|can't|couldn't|wouldn't|won't|let me|let us|let him|let her|please|and then|"
    rf"'ll) {_ADVERB})",
    "{have}": rf"\b(?:had|have|has|having|was|were|been|be|being|is|are|'d|'ve|got) {_ADVERB}",
    "{the}": r"\b(?:the|a|an|this|that|his|her|my|your|their|its|our|one|no|some|any|every|each|"
    r"another) (?:\w+ ){0,1}",
    "{it}": r" (?:it|him|her|them|me|us|you|the|a|an|his|my|your|their|its|this|that|these|those|"
    r"up|round|around|off|down|out|away|open)\b",
    "{ship}": r"(?:sail|ship|boat|deck|mast|stern|vessel|canoe|anchor|wave|port|starboard)",
}
"""What the names in the table stand for."""
_OFTEN_OPEN = frozenset(
    ("read", "lead", "wound", "tear", "tears", "bow", "bows", "row", "sow", "close", "live")
)
"""Where the rules leave these open, it is worth asking. The others have one common reading, which
every engine takes, and a rare one, which the rules look for."""
_NEARBY = 60
_CLOSE_BY = 16
_SENTENCE_BREAK = re.compile(r"[.!?…][\"”’')]*\s|\n\s*\n")


@dataclass(frozen=True, slots=True)
class Reading:
    """One of the ways to say a word."""

    ipa: str
    meaning: str
    cues: re.Pattern[str]
    """What stands around the word when this reading is meant."""


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One place where such a word stands."""

    word: str
    start: int
    end: int
    readings: tuple[Reading, ...]
    chosen: Reading | None
    """What the words around it say, or ``None`` if they say nothing or contradict each other."""

    @property
    def is_open(self) -> bool:
        """Whether somebody who understands the sentence should decide."""
        return self.chosen is None and self.word.lower() in _OFTEN_OPEN


def occurrences(text: str) -> Iterator[Occurrence]:
    """Find every word with two readings and decide what can be decided."""
    for match in _words().finditer(text):
        readings = _table()[match[0].lower()]
        chosen = _chosen(text, match, readings)
        yield Occurrence(match[0], match.start(), match.end(), readings, chosen)


def _chosen(text: str, match: re.Match[str], readings: tuple[Reading, ...]) -> Reading | None:
    word = match[0]
    if word == "August":
        return None  # the month
    before = _SENTENCE_BREAK.split(text[max(0, match.start() - _NEARBY) : match.start()])[-1]
    after = _SENTENCE_BREAK.split(text[match.end() : match.end() + _NEARBY])[0]
    if word == "Polish" and before.strip(' “"‘('):
        return readings[0]
    around = re.sub(r"\s+", " ", f"{before}{_AT}{after}".replace("’", "'")).lower()
    fitting = [reading for reading in readings if reading.cues.search(around)]
    if len(fitting) > 1:
        at = around.index(_AT)
        close_by = around[max(0, at - _CLOSE_BY) : at + _CLOSE_BY]
        fitting = [reading for reading in fitting if reading.cues.search(close_by)] or fitting
    return fitting[0] if len(fitting) == 1 else None


@lru_cache(maxsize=1)
def _table() -> dict[str, tuple[Reading, ...]]:
    text = (files("recitara.pronunciation") / "data" / "readings.toml").read_text(encoding="utf-8")
    return {
        word: tuple(Reading(r["ipa"], r["meaning"], _pattern(r["cues"])) for r in readings)
        for word, readings in tomllib.loads(text).items()
    }


def _pattern(cues: Iterable[str]) -> re.Pattern[str]:
    joined = "|".join(cues) or r"(?!)"
    for name, pattern in _SHORT.items():
        joined = joined.replace(name, pattern)
    return re.compile(joined)


@lru_cache(maxsize=1)
def _words() -> re.Pattern[str]:
    return re.compile(rf"(?<![\w'’-])(?:{'|'.join(_table())})(?![\w'’])", re.IGNORECASE)
