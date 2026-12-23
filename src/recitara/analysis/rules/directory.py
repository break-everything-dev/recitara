"""Who is who: finds the person behind a name, a description or a mention."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from recitara.analysis.names import (
    gender_of_name,
    is_generic,
    is_plural,
    parse_name,
    same_name,
    slug,
)
from recitara.domain.cast import NARRATOR_ID, Cast, CharacterRole
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender


@dataclass(slots=True)
class Person:
    """What the rules need to know about somebody."""

    id: str
    names: list[str]
    gender: Gender | None = None
    is_group: bool = False
    words: Counter[str] = field(default_factory=Counter)
    is_away: bool = False
    """Somebody without a name who is not in this chapter, so "the boy" is another one."""

    @property
    def name(self) -> str:
        """The name to show."""
        return self.names[0]


class Directory:
    """People by all the names they go by."""

    def __init__(self, people: Iterable[Person] = ()) -> None:
        self.people = list(people)
        self._refresh()

    @classmethod
    def of(cls, cast: Cast) -> "Directory":
        """The directory of a finished cast, without the narrator."""
        return cls(
            Person(
                id=character.id,
                names=[character.name, *character.aliases],
                gender=None
                if character.design.gender.basis is Basis.DEFAULT
                or character.design.gender.value is Gender.NEUTRAL
                else character.design.gender.value,
                is_group=character.role is CharacterRole.GROUP,
            )
            for character in cast.characters
            if character.id != NARRATOR_ID
        )

    def add(self, name: str) -> Person:
        """Enter somebody new."""
        person = Person(
            slug(name, {p.id for p in self.people}),
            [name],
            gender_of_name(name),
            is_plural(name),
        )
        self.people.append(person)
        self._refresh()
        return person

    def send_away(self, person: Person) -> None:
        """Let nothing mean this person until they are brought back."""
        person.is_away = True
        self._refresh()

    def bring_back(self, person: Person) -> None:
        """Undo ``send_away``."""
        person.is_away = False
        self._refresh()

    def get(self, person_id: str) -> Person | None:
        """Look somebody up by id."""
        return next((p for p in self.people if p.id == person_id), None)

    def find(self, name: str) -> Person | None:
        """The one person this name fits, or ``None`` if it fits nobody or several."""
        if name.lower().startswith("one of "):  # one of the twins speaks with their voice
            name = re.sub(r"(?i)^one of\s+", "", name)
        wanted = _plain(name)
        here = [p for p in self.people if not p.is_away]
        exact = [p for p in here if any(_plain(n) == wanted for n in p.names)]
        if len(exact) == 1:
            return exact[0]
        if exact or is_generic(name):
            return None
        fitting = [p for p in here if any(same_name(name, n) for n in p.names)]
        if fitting:
            return fitting[0] if len(fitting) == 1 else None
        words = name.split()
        has_epithet = len(words) > 1 and words[-1][:1].isupper() and "of" not in words
        if has_epithet and not parse_name(name).is_proper:  # "the astonished Dorothy"
            return self.find(words[-1])
        return None

    def mentions(self, text: str) -> list[tuple[int, int, Person]]:
        """Everybody named in ``text``: start, end, person, from left to right.

        "Sir Simon's tombstone" is about a tombstone, so possessives do not count.
        """
        if self._pattern is None:
            return []
        return [
            (match.start(), match.end(), person)
            for match in self._pattern.finditer(text)
            if not text.startswith(("'s", "’s"), match.end())
            and (person := self.find(match.group())) is not None
        ]

    def _refresh(self) -> None:
        self._pattern: re.Pattern[str] | None = None
        first_names = Counter(
            word for p in self.people for word in {w for n in p.names for w in _name_words(n)}
        )
        for person in self.people:
            # "Virginia" also stands for "Miss Virginia E. Otis", if there is only one.
            for name in tuple(person.names):
                first = next(iter(_name_words(name)), "")
                known = any(_plain(first) == _plain(n) for n in person.names)
                if len(first) > 2 and first_names[first] == 1 and not known:
                    person.names.append(first)
        patterns = {_pattern_for(n) for p in self.people if not p.is_away for n in p.names}
        if patterns:
            longest_first = sorted(patterns, key=len, reverse=True)
            self._pattern = re.compile("|".join(longest_first))


def _plain(name: str) -> str:
    return re.sub(r"^(?:the|an?|that|this)\s+", "", " ".join(name.lower().split())).rstrip(".")


def _name_words(name: str) -> list[str]:
    """The words of a proper name with their capitals: Virginia, Otis."""
    parsed = parse_name(name)
    if not parsed.is_proper:
        return []
    return [
        w for w in re.findall(r"[\w'’-]+", name) if w[:1].isupper() and w.lower() in parsed.words
    ]


def _pattern_for(name: str) -> str:
    parsed = parse_name(name)
    if parsed.is_proper or not parsed.words:
        body = r"\s+".join(re.escape(word) for word in name.split())
        return rf"\b{body}(?!\w)"
    noun = re.escape(parsed.noun)
    whose = "the|that|his|her|our|poor|old"
    if parsed.owner:
        whose += "|" + r"\s+".join(map(re.escape, parsed.owner.split())) + "['’]s?"
    return rf"\b(?i:{whose})\s+(?:[\w'’-]+\s+){{0,3}}?(?i:{noun})\b"
