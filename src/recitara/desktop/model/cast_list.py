"""Finding and ordering people in a cast that may have fifty of them."""

import unicodedata
from collections.abc import Callable, Iterable
from enum import StrEnum

from recitara.domain.cast import Character, CharacterRole
from recitara.domain.evidence import Basis


class CastFilter(StrEnum):
    """Which part of the cast to show."""

    ALL = "all"
    INFERRED = "inferred"
    LOCKED = "locked"
    PHASES = "phases"


FILTERS = {
    CastFilter.ALL: "Everyone",
    CastFilter.INFERRED: "Mostly inferred",
    CastFilter.LOCKED: "Voice locked",
    CastFilter.PHASES: "Voice changes",
}


def is_mostly_inferred(character: Character) -> bool:
    """Whether the book itself says little or nothing about this voice."""
    d = character.design
    attributes = (d.gender, d.age, d.pitch, d.pace, d.timbre, d.accent)
    return sum(a.basis in {Basis.DOCUMENTED, Basis.USER} for a in attributes) < 2


_PASSES: dict[CastFilter, Callable[[Character], bool]] = {
    CastFilter.ALL: lambda _: True,
    CastFilter.INFERRED: is_mostly_inferred,
    CastFilter.LOCKED: lambda c: c.voice_locked,
    CastFilter.PHASES: lambda c: len(c.phases) > 1,
}


def simplify(text: str) -> str:
    """Return a text without accents and capitals, for finding things."""
    apart = unicodedata.normalize("NFD", text)
    return "".join(c for c in apart if not unicodedata.category(c).startswith("M")).casefold()


def filter_cast(
    characters: Iterable[Character], query: str, which: CastFilter = CastFilter.ALL
) -> list[Character]:
    """Return those who pass the filter and have every word of the query in their names."""
    words = simplify(query).split()

    def wanted(character: Character) -> bool:
        names = simplify(" ".join((character.name, *character.aliases)))
        return _PASSES[which](character) and all(word in names for word in words)

    return [character for character in characters if wanted(character)]


ROLE_HEADINGS = {
    CharacterRole.NARRATOR: "Narrator",
    CharacterRole.MAIN: "Leading parts",
    CharacterRole.SUPPORTING: "Supporting parts",
    CharacterRole.MINOR: "Small parts",
    CharacterRole.GROUP: "Voices together",
}
"""In the order in which a programme prints them."""


def group_by_role(
    characters: Iterable[Character],
) -> list[tuple[CharacterRole, list[Character]]]:
    """Order the cast as in a programme: by importance, then by number of lines."""
    people = sorted(characters, key=lambda c: -c.line_count)
    groups = [(role, [c for c in people if c.role is role]) for role in ROLE_HEADINGS]
    return [(role, members) for role, members in groups if members]
