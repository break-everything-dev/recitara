"""The list of names and unusual words: what a person reads there, and what comes first."""

import unicodedata
from collections.abc import Sequence
from typing import Any

from recitara.contract.wording.format import count
from recitara.contract.words import WordInfo
from recitara.domain.evidence import Basis

AT_FIRST = 25
"""So many words at a time. The list is sorted so that the first ones are worth the minute."""

_LETTERS = "letter by letter"
_KNOWN = {
    Basis.USER: "Your choice",
    Basis.DOCUMENTED: "From the book",
    Basis.INFERRED: "Inferred",
    Basis.DEFAULT: "Left to the voice",
}


def summary(words: Sequence[WordInfo]) -> str:
    """Say how much there is to do: little, if the first ones are right."""
    if not words:
        return "There are no names or unusual words in this book."
    doubtful = sum(not word.sure for word in words)
    doubts = f"{count(doubtful, 'doubtful one')}" if doubtful else "none doubtful"
    return (
        f"{count(len(words), 'word')}, {doubts}. Listen to the first few: a mistake there would "
        "be heard most often."
    )


def in_order(words: Sequence[WordInfo], before: Sequence[str]) -> list[str]:
    """Return the words in the order in which they stood ``before``, new ones on top."""
    now = [word.written for word in words]
    if not before:
        return now
    known = set(before)
    return [word for word in now if word not in known] + [w for w in before if w in set(now)]


def matching(words: Sequence[WordInfo], search: str) -> list[WordInfo]:
    """Find words by how they are written, with or without their accents, or said."""
    wanted = _plain(search)
    if not wanted:
        return list(words)
    return [word for word in words if wanted in _plain(word.written) or wanted in _plain(word.said)]


def is_listed(words: Sequence[WordInfo], written: str) -> bool:
    """Return whether there is an entry for exactly this word."""
    return any(word.written.casefold() == written.strip().casefold() for word in words)


def row(word: WordInfo) -> dict[str, Any]:
    """Return what the list shows of a word before it is opened."""
    return {
        "word": word.written,
        "said": spoken(word),
        "basis": word.basis.value,
        "known": _KNOWN[word.basis],
        "doubtful": not word.sure,
        "often": count(word.count, "time"),
    }


def spoken(word: WordInfo) -> str:
    """Return how a word is said, for reading aloud."""
    if word.basis is Basis.DEFAULT and not word.by_voice and word.said != _LETTERS:
        return f"probably {word.said}" if word.said else "as the voice reads it"
    return word.said


def details(word: WordInfo) -> dict[str, Any]:
    """Return what an opened entry adds: the sentence, how we know, and what can be changed."""
    place = f"Chapter {word.first.chapter + 1}" if word.first else ""
    ipa = f"/{word.ipa}/" if word.ipa else ""
    return {
        "sentence": word.sentence,
        "about": "  ·  ".join(part for part in (place, _why(word), ipa) if part),
        "typed": word.said if word.said != _LETTERS else "",
        "chosen": word.basis is Basis.USER,
    }


def expected(words: Sequence[WordInfo], written: str, said: str) -> list[WordInfo]:
    """Return how the list will look once the service has heard of a decision."""
    changes = {"said": said, "ipa": "", "basis": Basis.USER, "sure": True, "reason": ""}
    return [
        word.model_copy(update=changes) if said and word.written == written else word
        for word in words
    ]


def _why(word: WordInfo) -> str:
    if word.basis is Basis.USER:
        return "You decided."
    told = [f"The book says: “{word.quote}”"] if word.quote else []
    if word.basis is Basis.DEFAULT:
        told.append(
            "This is how the voice reads it by itself."
            if word.by_voice
            else "It looks regular, so the voice reads it by itself."
        )
    elif word.reason:
        told.append(word.reason[:1].upper() + word.reason[1:].rstrip(".") + ".")
    if word.origin:
        told.append(f"Origin: {word.origin}.")
    return " ".join(told)


def _plain(text: str) -> str:
    parts = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in parts if char.isalnum())
