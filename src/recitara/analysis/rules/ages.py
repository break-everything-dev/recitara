"""How old somebody is, from plain statements and from "old", "young" and "little"."""

import re
from collections import Counter

from recitara.analysis.evidence import cite
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.directory import Person
from recitara.domain.book import Book
from recitara.domain.evidence import Attributed, Basis, Evidence

_UNITS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen"
)
_ONES = {word: n for n, word in enumerate(_UNITS.split(), start=1)}
_TENS = {
    word: n * 10
    for n, word in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], start=2
    )
}
_NUMBER = rf"(?:\d{{1,3}}|(?:{'|'.join(_TENS)})(?:[- ](?:{'|'.join(_ONES)}))?|{'|'.join(_ONES)})"
_STATED = re.compile(
    rf"\b(?:(?:girl|boy|child|lad|man|woman|lady|gentleman|youth|person) of (?:about |some )?"
    rf"(?P<of>{_NUMBER})\b(?! (?:the|his|her|them))|aged (?P<aged>{_NUMBER})\b"
    rf"|(?P<years>{_NUMBER}) years (?:old|of age)\b)",
    re.IGNORECASE,
)
_ADJECTIVES = {"elderly": 68, "aged": 75, "old": 70, "middle-aged": 48, "young": 22, "little": 9}
_ADJECTIVE = re.compile(rf"\b({'|'.join(_ADJECTIVES)})\b", re.IGNORECASE)
_REACH = 80
"""Characters between a name and the statement about its age."""


def age_of(person: Person, book: Book, index: BookIndex) -> Attributed[int] | None:
    """The age the book gives or suggests, or ``None``."""
    names = "|".join(re.escape(name) for name in sorted(person.names, key=len, reverse=True))
    mention = re.compile(rf"\b(?:{names})\b")
    hints: Counter[str] = Counter()
    examples: dict[str, Evidence] = {}
    for chapter in book.chapters:
        for match in mention.finditer(chapter.text):
            sentence_end = re.compile(r"[.!?]\s").search(chapter.text, match.end())
            limit = min(
                match.end() + _REACH, sentence_end.start() if sentence_end else len(chapter.text)
            )
            if stated := _STATED.search(chapter.text, match.end(), limit):
                number = _as_number(next(g for g in stated.groups() if g))
                if 1 <= number <= 120:
                    proof = cite(index.at(chapter, stated.start()), stated.start(), stated.end())
                    return Attributed(
                        value=number, basis=Basis.DOCUMENTED, confidence=0.85, evidence=(proof,)
                    )
            before = chapter.text[max(0, match.start() - 12) : match.end()]
            if adjective := _ADJECTIVE.search(before):
                word = adjective.group().lower()
                hints[word] += 1
                start = max(0, match.start() - 12) + adjective.start()
                examples.setdefault(word, cite(index.at(chapter, start), start, match.end()))
    if not hints:
        return None
    word, _ = hints.most_common(1)[0]
    return Attributed(
        value=_ADJECTIVES[word],
        basis=Basis.INFERRED,
        confidence=0.5,
        reason=f"Called {word!r} in the text.",
        evidence=(examples[word],),
    )


def _as_number(text: str) -> int:
    if text.isdigit():
        return int(text)
    return sum(_TENS.get(word, 0) + _ONES.get(word, 0) for word in re.split(r"[- ]", text.lower()))
