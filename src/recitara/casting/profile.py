"""Collects everything the book says about a character, with a note of where it was said."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from recitara.domain.cast import Character, CharacterRole
from recitara.domain.evidence import Evidence

_ABOUT_VOICE = re.compile(
    r"voice|speech|speak|tone|accent|manner|diction|talk|sound", re.IGNORECASE
)
_VOICE_NEARBY = re.compile(
    r"\b(?:voice|tones?|whisper|murmur|speaks?|speaking|spoke|says|said|talks?|talking|drawl)\b",
    re.IGNORECASE,
)
_NEGATED = re.compile(
    r"\b(?:not|no|never|without|hardly|neither|nor|isn't|less)\s"
    r"(?:(?:at all|in the least|very|too|particularly|exactly|an?|the|so)\s)*$",
    re.IGNORECASE,
)
_LIKENED = re.compile(r"\b(?:like|as)\s(?:an?|the|some)\s(?:\w+\s)?$", re.IGNORECASE)
_WHO_THEY_ARE = re.compile(r"\s(?:of|who|whom|which|that|whose|with|to|in|from|at)\s|[,;.:(]\s?")


@dataclass(frozen=True, slots=True)
class Statement:
    """One thing said about a character."""

    text: str
    origin: str
    """For the reviewer: 'speech style', 'summary', 'name'."""
    about_voice: bool = False
    evidence: tuple[Evidence, ...] = ()

    @property
    def identity_ends(self) -> int:
        """Where the text stops saying who this is and starts talking about others.

        'The old housekeeper | who warns the young American of the ghost'.
        """
        boundary = _WHO_THEY_ARE.search(self.text, 4)
        return boundary.start() if boundary else len(self.text)

    def find(self, pattern: re.Pattern[str], *, identity: bool = False) -> re.Match[str] | None:
        """Return the first match that is not negated: 'not at all shy' is no shyness.

        With ``identity`` only the part that says who the character is counts, and what
        they are likened to: 'talks like an oracle'.
        """
        for match in pattern.finditer(self.text):
            before = self.text[: match.start()]
            is_them = match.end() <= self.identity_ends or _LIKENED.search(before)
            if not _NEGATED.search(before) and (is_them or not identity):
                return match
        return None

    def quote(self, found: re.Match[str]) -> str:
        """Return a few words around a match, so that a reason can be checked at a glance."""
        if len(self.text) <= 60:
            return f"‘{self.text}’ ({self.origin})"
        start = self.text.rfind(" ", 0, max(0, found.start() - 18)) + 1
        end = self.text.find(" ", min(len(self.text), found.end() + 18))
        passage = self.text[start : end if end >= 0 else len(self.text)].strip(" ,;.")
        return f"‘{'…' if start else ''}{passage}{'…' if end >= 0 else ''}’ ({self.origin})"


@dataclass(frozen=True, slots=True)
class Profile:
    """A character sketch in the order in which it should be believed."""

    statements: tuple[Statement, ...]
    names: Statement
    role: CharacterRole

    def search(
        self, words: str, *, identity: bool = False, names: bool = False
    ) -> Iterator[tuple[Statement, re.Match[str]]]:
        """Yield each statement that contains one of ``words``, with the first match."""
        pattern = re.compile(rf"\b(?:{words})\b", re.IGNORECASE)
        for statement in self.statements:
            if found := statement.find(pattern, identity=identity and not statement.about_voice):
                yield statement, found
        if names and (found := self.names.find(pattern)):
            yield self.names, found


def profile_of(character: Character, *, phase: str = "") -> Profile:
    """Return the sketch of ``character``, during ``phase`` if a label is given.

    What the book says about speech comes first, then other traits, then the summary.
    """
    traits = [
        Statement(
            text=trait.detail.value,
            origin=trait.attribute.strip().lower() or "trait",
            about_voice=_ABOUT_VOICE.search(trait.attribute) is not None,
            evidence=trait.detail.evidence,
        )
        for trait in character.traits
    ]
    traits.sort(key=lambda statement: not statement.about_voice)
    summary = [Statement(character.summary, "summary")] if character.summary else []
    label = [Statement(phase, "this part of the book")] if phase else []
    return Profile(
        statements=(*label, *traits, *summary),
        names=Statement(", ".join((character.name, *character.aliases)), "name"),
        role=character.role,
    )


def describes_voice(statement: Statement, found: re.Match[str]) -> bool:
    """Whether a match is about the voice: 'a low voice' is, 'a low room' is not."""
    if statement.about_voice:
        return True
    nearby = statement.text[max(0, found.start() - 30) : found.end() + 30]
    return _VOICE_NEARBY.search(nearby) is not None
