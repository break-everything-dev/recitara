"""What a chapter heading can look like."""

import re
import unicodedata
from dataclasses import dataclass

from recitara.ingest.document import Block

_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_TEENS = [
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_ORDINALS = [
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_WORDS = {word: n for n, word in enumerate(_UNITS + _TEENS, 1)}
_WORDS |= {word: n for n, word in enumerate(_ORDINALS, 1)}
_WORDS |= {"last": 0} | {word: 10 * n for n, word in enumerate(_TENS, 2)}

_ROMAN = r"(?=[IVXLC])(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})|C[IVXL]{0,7}"
_WORD = "|".join(sorted(_WORDS, key=len, reverse=True))
_KEYWORDS = "chapter|stave|letter|book|part|act|scene|canto|volume"
_NUMBER = rf"(?:\d{{1,4}}|(?-i:{_ROMAN}|{_ROMAN.lower()})|(?:{_WORD})(?:[- ](?:{_WORD}))?)"
KEYWORD_LINE = re.compile(
    rf"_?(?P<kw>{_KEYWORDS})(?:\s+|(?=(?-i:[IVXL])))(?:the\s+)?(?P<num>{_NUMBER})(?![\w’'])"
    r"(?P<rest>\s*[.:,—–-]*\s*(?P<title>.{0,100}?))_?",
    re.I,
)
"""A whole line such as ``CHAPTER IV.`` or ``Stave one: Marley``."""

SPECIAL = re.compile(
    r"_?(preface|introduction|prologue|epilogue|epigraph|foreword|afterword|etymology|extracts"
    r"|conclusion|author['’]s note|dedication)\b[^\n]{0,60}",
    re.I,
)
_BARE_ROMAN = re.compile(rf"(?P<num>{_ROMAN})\.?")
_BARE_DIGIT = re.compile(r"(?P<num>\d{1,3})\.?")
_ROMAN_TITLE = re.compile(rf"(?P<num>{_ROMAN})\s*[.:—–]\s*(?=[\"“‘']?[A-Z])[^\n]{{1,80}}")
_DIGIT_TITLE = re.compile(r"(?P<num>\d{1,3})\s*[.:—–]\s*(?=[\"“‘']?[A-Z])[^\n]{1,80}(?<![.,;])")


@dataclass(frozen=True)
class Candidate:
    """A block that could open a chapter, and the family of headings it belongs to."""

    family: str
    number: int = 0
    keyword: str = ""


def classify(block: Block) -> Candidate | None:
    """Say what kind of heading ``block`` could be, if any."""
    lines = block.text.split("\n")
    first = lines[0].strip()
    if len(lines) > 4 or len(block.text) > 200 or not first:
        return None
    if match := KEYWORD_LINE.fullmatch(first):
        title = match["title"]
        if title[:1].islower() or (title and len(first) > 90):
            return None
        return Candidate("keyword", number_value(match["num"]), match["kw"].lower())
    for family, pattern in (
        ("roman", _BARE_ROMAN),
        ("digit", _BARE_DIGIT),
        ("roman-title", _ROMAN_TITLE),
        ("digit-title", _DIGIT_TITLE),
    ):
        if match := pattern.fullmatch(first):
            return Candidate(family, number_value(match["num"]))
    if is_capitals(block):
        return Candidate("capitals")
    return None


def is_capitals(block: Block) -> bool:
    """A short heading set in capitals with room above it."""
    lines = block.text.split("\n")
    first = lines[0].strip('_ "“”')
    letters = [c for c in first if c.isalpha()]
    return (
        block.gap >= 2
        and len(lines) <= 2
        and len(first) <= 70
        and len(letters) >= 3
        and all(c.isupper() for c in letters)
        and not _BARE_ROMAN.fullmatch(first)
    )


def number_value(text: str) -> int:
    """Read an arabic, roman or spelled-out number."""
    lowered = text.lower()
    if lowered.isdigit():
        return int(lowered)
    parts = re.split(r"[- ]", lowered)
    if all(part in _WORDS for part in parts):
        return sum(_WORDS[part] for part in parts)
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total = 0
    for here, after in zip(lowered, [*lowered[1:], "i"], strict=True):
        total += -values[here] if values[here] < values[after] else values[here]
    return total


def key(text: str) -> str:
    """A heading reduced to its words, so that a contents entry can be matched to it."""
    folded = unicodedata.normalize("NFKC", text).casefold().replace("’", "").replace("'", "")
    return " ".join(re.findall(r"[^\W_]+", folded))
