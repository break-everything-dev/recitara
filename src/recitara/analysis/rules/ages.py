"""How old somebody is, from plain statements and from "old", "young" and "little"."""

import re
from collections import Counter

from recitara.analysis.evidence import cite
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.directory import Directory, Person
from recitara.domain.book import Book
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.voice import Gender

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
_WAS = (
    r"was\s+(?:(?:now|then|only|just|about|some|barely|nearly|almost|over|already|not\s+yet|"
    r"perhaps|at\s+(?:least|most))\s+)*"
    rf"(?P<was>(?!(?:one|two)\b){_NUMBER})\b(?=\s*(?:[,.;:!?)—–]|$|years\s+(?:old|of\s+age)\b|"
    r"(?:now|then|and|but|when|last|next|this|that|at\s+the\s+time)\b))"
)
"""A bare number after "was" is an age if nothing is counted: not "was ten minutes late"."""
_NAMED_WAS = re.compile(rf"(?:,?\s+who)?\s+{_WAS}", re.IGNORECASE)
_PRONOUN_WAS = re.compile(rf"\b(?P<pronoun>he|she)\s+{_WAS}", re.IGNORECASE)
_REMEMBERED = re.compile(
    r"\b(?:when|since|until|till|if|before|remember\w*|as\s+a)\b[^,.;:!?]*$", re.IGNORECASE
)
"""In front of an age somebody had once, or may have some day: "when Jane was sixteen"."""
_SENTENCE_END = re.compile(r"[.!?][”’\"']*\s")
_ADJECTIVES = {"elderly": 68, "aged": 75, "old": 70, "middle-aged": 48, "young": 22, "little": 9}
_ADJECTIVE = re.compile(rf"\b({'|'.join(_ADJECTIVES)})\b", re.IGNORECASE)
_REACH = 80
"""Characters between a name and the statement about its age."""


def age_of(
    person: Person, directory: Directory, book: Book, index: BookIndex
) -> Attributed[int] | None:
    """The age the book gives or suggests, or ``None``. A stated age beats any adjective."""
    names = "|".join(re.escape(name) for name in sorted(person.names, key=len, reverse=True))
    mention = re.compile(rf"\b(?:{names})\b")
    hints: Counter[str] = Counter()
    examples: dict[str, Evidence] = {}
    for chapter in book.chapters:
        for match in mention.finditer(chapter.text):
            if stated := _stated(person, directory, chapter.text, match.end()):
                number, start, end = stated
                proof = cite(index.at(chapter, start), start, end)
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


def _stated(
    person: Person, directory: Directory, text: str, start: int
) -> tuple[int, int, int] | None:
    """The age stated behind a mention that ends at ``start``, and where it stands."""
    first_end = _SENTENCE_END.search(text, start)
    here = first_end.start() + 1 if first_end else len(text)
    second_end = _SENTENCE_END.search(text, first_end.end()) if first_end else None
    there = second_end.start() + 1 if second_end else len(text)
    found = _NAMED_WAS.match(text, start, here) or _STATED.search(
        text, start, min(start + _REACH, here)
    )
    if found is None:
        # "Tom opened the door. He was about twelve years old."
        found = _PRONOUN_WAS.search(text, start, there)
        if found is None or not _means(person, found["pronoun"]):
            return None
        others = directory.mentions(text[start : found.start()])
        if any(other is not person and _means(other, found["pronoun"]) for *_, other in others):
            return None
    if _REMEMBERED.search(text, max(0, start - _REACH), found.start()):
        return None
    number = _as_number(next(v for k, v in found.groupdict().items() if v and k != "pronoun"))
    return (number, found.start(), found.end()) if 1 <= number <= 120 else None


def _means(person: Person, pronoun: str) -> bool:
    wanted = Gender.MALE if pronoun.lower() == "he" else Gender.FEMALE
    return not person.is_group and person.gender in (wanted, None)


def _as_number(text: str) -> int:
    if text.isdigit():
        return int(text)
    return sum(_TENS.get(word, 0) + _ONES.get(word, 0) for word in re.split(r"[- ]", text.lower()))
