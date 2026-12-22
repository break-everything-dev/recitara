"""Pass 1, first part: walk through the whole book and note who is in it."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import partial

from recitara.analysis.answers import PeopleNotes, PersonNote, Sex, Topic, Weight
from recitara.analysis.evidence import locate
from recitara.analysis.names import gender_of_name, is_plural
from recitara.analysis.passages import (
    BookIndex,
    Budget,
    Passage,
    estimate_tokens,
    in_chunks,
    share_context,
)
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.domain.cast import Character, CharacterRole
from recitara.domain.evidence import Evidence
from recitara.domain.voice import Gender
from recitara.ports import Progress, UnusableAnswerError

STAGE = "characters"
_MOST_TEXT = 24_000
_MOST_ANSWER = 12_000
_OVERLAP = 2


@dataclass(frozen=True, slots=True)
class Sighting:
    """One observation, checked against the text."""

    number: int
    about: Topic
    learnt: str
    paragraph: int
    evidence: Evidence | None


@dataclass(slots=True)
class Entry:
    """Somebody as noted in one part of the book, or joined from several parts."""

    names: list[str]
    gender: Gender | None = None
    is_group: bool = False
    speaks: bool = False
    weight: Weight = Weight.MINOR
    sightings: list[Sighting] = field(default_factory=list)
    parts: dict[int, str] = field(default_factory=dict)
    """The name used in each part. Two proper names in one part are two people."""
    known_id: str = ""
    """Id in the cast of an earlier book, if this is where the entry comes from."""

    @property
    def name(self) -> str:
        """The name to show."""
        return self.names[0]

    @classmethod
    def of(cls, character: Character) -> "Entry":
        """Somebody from an earlier book, who may or may not return in this one."""
        gender = character.design.gender.value
        return cls(
            [character.name, *character.aliases],
            gender=None if gender is Gender.NEUTRAL else gender,
            is_group=character.role is CharacterRole.GROUP,
            known_id=character.id,
        )


class PeopleReader:
    """Reads the book in parts as large as the model can take."""

    def __init__(
        self, title: str, index: BookIndex, questions: Questions, progress: Progress
    ) -> None:
        self._title = title
        self._index = index
        self._questions = questions
        self._progress = progress
        self._budget: Budget = share_context(
            questions.context_tokens,
            load_prompt("people").system.template,
            most_text=_MOST_TEXT,
            most_answer=_MOST_ANSWER,
        )
        self._seen = 0
        self._position = (0, 1)
        self.storytellers: list[str] = []
        """Names of whoever seemed to tell the story, one per part that has an "I"."""
        self.problems: list[str] = []
        """Parts the model could not read, for the user to know."""

    def read(self) -> list[Entry]:
        """Everybody in every part, not yet joined."""
        parts = list(
            in_chunks(
                self._index.readable(),
                lambda passage: estimate_tokens(passage.text) + 4,
                self._budget.text_tokens,
                overlap=_OVERLAP,
            )
        )
        entries: list[Entry] = []
        for number, part in enumerate(parts):
            self._progress.update(STAGE, number, len(parts), "Looking for characters")
            label = f"{number + 1} of {len(parts)}"
            self._position = (number, len(parts))
            answers = in_parts(part, partial(self._ask, label), self._give_up)
            for half, notes in enumerate(answers):
                self.storytellers += [notes.storyteller] if notes.storyteller else []
                key = number * 100 + half
                entries += [self._entry(note, key) for note in notes.people if note.name]
        self._progress.update(STAGE, len(parts), len(parts), "Looking for characters")
        return entries

    def _ask(self, label: str, passages: list[Passage]) -> PeopleNotes:
        return self._questions.ask(
            "people",
            PeopleNotes,
            max_output_tokens=self._budget.answer_tokens,
            title=self._title,
            part=label,
            text=numbered(passages),
        )

    def _give_up(self, passages: list[Passage], error: UnusableAnswerError) -> PeopleNotes:
        """Carry on: whoever appears only here is still found when the lines are read."""
        first, last = passages[0].number, passages[-1].number
        message = f"No characters noted in paragraphs {first} to {last}: {error}"
        self.problems.append(message)
        self._progress.update(STAGE, *self._position, message)
        return PeopleNotes(people=[])

    def _entry(self, note: PersonNote, part: int) -> Entry:
        sightings: list[Sighting] = []
        for seen in note.observations:
            if seen.learnt or seen.quote:
                self._seen += 1
                evidence = locate(seen.quote, self._index, seen.paragraph)
                sightings.append(
                    Sighting(self._seen, seen.about, seen.learnt, seen.paragraph, evidence)
                )
        is_group = note.is_group or is_plural(note.name)
        # Titles do not lie, and models sometimes do.
        gender = gender_of_name(note.name) or _gender(note.gender)
        return Entry(
            names=list(dict.fromkeys([note.name, *(a for a in note.aliases if a)])),
            gender=None if is_group else gender,
            is_group=is_group,
            speaks=note.speaks,
            weight=note.weight,
            sightings=sightings,
            parts={part: note.name},
        )


def numbered(passages: Iterable[Passage]) -> str:
    """Paragraphs with the numbers a model refers to."""
    return "\n\n".join(f"[{p.number}] {p.text}" for p in passages)


def _gender(sex: Sex) -> Gender | None:
    return None if sex is Sex.UNKNOWN else Gender(sex.value)
