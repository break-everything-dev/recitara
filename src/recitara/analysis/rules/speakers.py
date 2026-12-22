"""Works out who says each line from the words around it, as a careful reader would."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

from recitara.analysis.names import gender_of_name, is_generic, parse_name, with_surname_of
from recitara.analysis.rules.directory import Directory, Person
from recitara.analysis.segmentation import Piece
from recitara.analysis.tags import (
    PRONOUNS,
    Tag,
    sentences,
    subject_of,
    tag_after,
    tag_before,
)
from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID
from recitara.domain.evidence import Basis
from recitara.domain.script import SegmentKind
from recitara.domain.voice import Gender

_MEMORY = 8
"""Turns of a conversation that are remembered when nobody is named."""
_LARGEST_GAP = 2
"""Paragraphs of narration after which a conversation counts as over."""
_REACH = 6
"""Paragraphs to search backwards for the person behind "he"."""
_LONGEST_TAG = 8
"""Words of narration after a line that still belong to it; more is a story of its own."""
_GENDER = {"he": Gender.MALE, "she": Gender.FEMALE}
_SPOUSE_TITLE = {
    **dict.fromkeys(["wife", "lady", "mother", "mamma", "mama"], "Mrs."),
    **dict.fromkeys(["husband", "father", "papa"], "Mr."),
}
_BEFORE_ADDRESS = re.compile(
    r"(?:^|[,.!?;“\"‘'—-])\s*(?:(?:my|dear|dearest|poor|oh|little|ah|well|good)\s+)*$",
    re.IGNORECASE,
)
_AFTER_ADDRESS = re.compile(r"\s*(?:$|[,.!?;”\"’'—-])")
_BREAKS_SILENCE = re.compile(r"\b(?:spoke|speaking|broke\s+the\s+silence|began\s+to\s+speak)\b")


@dataclass(frozen=True, slots=True)
class Guess:
    """Who speaks a piece, and how sure the rules are."""

    speaker: str = UNKNOWN_ID
    confidence: float = 0.0
    basis: Basis = Basis.INFERRED
    is_certain: bool = False
    """The text names the speaker right next to the line: "said Mrs. Otis"."""
    tag: Tag | None = None
    tag_offset: int = 0
    """Where the text the tag was found in begins in the chapter."""


@dataclass(slots=True)
class _Turn:
    paragraph: int
    speaker: str
    text: str


class SpeakerRules:
    """Attributes the speech of one book, chapter by chapter."""

    def __init__(
        self, directory: Directory, *, storyteller: str = NARRATOR_ID, may_add: bool = False
    ) -> None:
        self._directory = directory
        self._storyteller = storyteller
        """Who "I" is."""
        self._may_add = may_add
        self._narration = ""
        """The chapter with everything spoken blanked out, so that offsets still fit."""

    def attribute(self, chapter: Chapter, pieces: Sequence[Piece]) -> list[Guess | None]:
        """One guess per piece; ``None`` for narration and headings."""
        self._narration = _without_speech(chapter, pieces)
        guesses: list[Guess | None] = [None] * len(pieces)
        numbered = list(enumerate(pieces))
        turns: list[_Turn] = []
        waiting: list[list[int]] = []
        for paragraph, group in groupby(numbered, key=lambda item: item[1].paragraph):
            members = list(group)
            spoken = [i for i, piece in members if piece.is_spoken]
            if not spoken:
                continue
            self._read_paragraph(chapter, pieces, members, turns, guesses)
            known = [g for i in spoken if (g := guesses[i]) is not None]
            text = " ".join(_text(chapter, pieces[i]) for i in spoken)
            if known:
                turns.append(_Turn(paragraph, known[-1].speaker, text))
                continue
            guess = self._whose_turn(paragraph, text, turns)
            for i in spoken:
                guesses[i] = guess
            turns.append(_Turn(paragraph, guess.speaker, text))
            if guess.speaker == UNKNOWN_ID:
                waiting.append(spoken)
        self._look_back(chapter, pieces, waiting, guesses)
        return guesses

    # --- One paragraph -------------------------------------------------------------------

    def _read_paragraph(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        members: list[tuple[int, Piece]],
        turns: list[_Turn],
        guesses: list[Guess | None],
    ) -> None:
        previous: Guess | None = None
        spoken = [i for i, piece in members if piece.is_spoken]
        for i, piece in members:
            if not piece.is_spoken:
                continue
            guess = self._from_tags(chapter, pieces, i, turns, previous)
            if guess is None and piece.continues and turns:
                guess = Guess(turns[-1].speaker, 0.9)
            if guess is None and previous is not None:
                guess = Guess(previous.speaker, previous.confidence * 0.95, previous.basis)
            guesses[i] = previous = guess or previous
        later = next((g for i in spoken if (g := guesses[i]) is not None), None)
        if later is None:
            later = self._from_action(chapter, pieces, members, turns)
        if later is not None:
            for i in spoken:
                if guesses[i] is None:
                    guesses[i] = Guess(later.speaker, later.confidence * 0.95, later.basis)

    def _from_tags(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        i: int,
        turns: list[_Turn],
        previous: Guess | None,
    ) -> Guess | None:
        """Read "said Mrs. Otis" after the line, or "Mrs. Otis said" before it."""
        here = pieces[i]
        after = pieces[i + 1] if i + 1 < len(pieces) else None
        if after and after.paragraph == here.paragraph and after.kind is SegmentKind.NARRATION:
            tag = tag_after(_text(chapter, after))
            if tag and tag.subject:
                return self._from_tag(chapter, tag, after.start, here, turns, previous)
        before = pieces[i - 1] if i else None
        if before is None or before.kind is not SegmentKind.NARRATION:
            return None
        if previous and previous.tag and previous.tag_offset == before.start:
            return previous  # the tag stands between two halves of one line
        text = _text(chapter, before)
        same_paragraph = before.paragraph == here.paragraph
        if same_paragraph or text.rstrip().endswith(":"):
            tag = tag_before(text)
            if tag and tag.subject:
                return self._from_tag(chapter, tag, before.start, here, turns, previous)
        if not same_paragraph and _BREAKS_SILENCE.search(last := sentences(text)[-1]):
            person, _ = self._resolve(chapter, subject_of(last), before.end, here, turns)
            return Guess(person, 0.8) if person else None
        return None

    def _from_tag(
        self,
        chapter: Chapter,
        tag: Tag,
        offset: int,
        here: Piece,
        turns: list[_Turn],
        previous: Guess | None,
    ) -> Guess | None:
        if previous and (wanted := _GENDER.get(tag.subject.lower())):
            # "Yes," said Tom. "But," he went on: the same paragraph, the same Tom.
            speaker = self._directory.get(previous.speaker)
            if speaker is not None and speaker.gender in (wanted, None):
                return Guess(speaker.id, 0.9, previous.basis, tag=tag, tag_offset=offset)
        person, is_named = self._resolve(chapter, tag.subject, offset + tag.start, here, turns)
        if person is None:
            return None
        certain = is_named and tag.is_direct
        confidence = (0.97 if certain else 0.9) if is_named else 0.8
        basis = Basis.DOCUMENTED if is_named else Basis.INFERRED
        return Guess(person, confidence, basis, certain, tag, offset)

    def _from_action(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        members: list[tuple[int, Piece]],
        turns: list[_Turn],
    ) -> Guess | None:
        """In ``Virginia blushed. “I cannot.”`` the one who acts is the one who speaks."""
        for i, piece in members:
            if piece.is_spoken:
                continue
            text = _text(chapter, piece)
            subject = subject_of(text)
            person, is_named = self._resolve(chapter, subject, piece.start, pieces[i], turns)
            if person is not None:
                return Guess(person, 0.65 if is_named else 0.5)
        return None

    # --- Names and pronouns ----------------------------------------------------------------

    def _resolve(
        self, chapter: Chapter, subject: str, offset: int, here: Piece, turns: list[_Turn]
    ) -> tuple[str | None, bool]:
        """The id behind a subject, and whether the text names it rather than hinting."""
        if not subject:
            return None, False
        word = subject.lower()
        if word == "i":
            return self._storyteller, True
        if word in PRONOUNS:
            person = self._behind_pronoun(chapter, word, offset, here, turns)
            return (person.id if person else None), False
        if (found := self._directory.find(subject)) is not None:
            return found.id, True
        if (relative := self._relative(chapter, subject, offset, here, turns)) is not None:
            return relative.id, True
        if is_generic(subject):
            gender = gender_of_name(subject)
            pronoun = {Gender.FEMALE: "she", Gender.MALE: "he"}.get(gender) if gender else None
            if pronoun and (person := self._behind_pronoun(chapter, pronoun, offset, here, turns)):
                return person.id, False
        if self._may_add and not parse_name(subject).is_proper:
            return self._directory.add(subject).id, True
        return None, False

    def _relative(
        self, chapter: Chapter, subject: str, offset: int, here: Piece, turns: list[_Turn]
    ) -> Person | None:
        """Read "his wife" as Mrs. Bennet when Mr. Bennet, or their daughter, is around."""
        determiner, *_ = subject.lower().split()
        title = _SPOUSE_TITLE.get(parse_name(subject).noun)
        if title is None or determiner not in ("his", "her", "their", "my"):
            return None
        addressed = [self._directory.get(i) for i in self._addressed(_text(chapter, here))]
        around = [
            *(person for person in addressed if person is not None),
            *self._talking(here.paragraph, turns),
            *self._named_before(chapter, offset, here.paragraph),
        ]
        for person in around:
            for name in person.names:
                spouse = self._directory.find(with_surname_of(title, name))
                if spouse is not None and spouse is not person:
                    return spouse
        return None

    def _behind_pronoun(
        self, chapter: Chapter, pronoun: str, offset: int, here: Piece, turns: list[_Turn]
    ) -> Person | None:
        if pronoun in ("they", "we"):
            return next(
                (p for p in self._named_before(chapter, offset, here.paragraph) if p.is_group), None
            )
        wanted = _GENDER[pronoun]
        addressed = self._addressed(_text(chapter, here)) if here.is_spoken else set()

        def fits(person: Person | None) -> bool:
            return (
                person is not None
                and not person.is_group
                and person.id not in addressed
                and person.gender in (wanted, None)
            )

        in_paragraph = [
            p
            for p in self._named_before(chapter, offset, here.paragraph, reach=0)
            if fits(p) and p.gender is wanted
        ]
        if in_paragraph:
            return in_paragraph[0]
        talking = self._talking(here.paragraph, turns)
        others = [p for p in talking[1:] if fits(p)]
        last = talking[:1] if talking and fits(talking[0]) else []
        if story := self._story_since(chapter, here.paragraph):
            told = [p for p in self._named_in(story) if fits(p)]
            for person in (*told, *last):
                if person.gender is wanted:
                    return person
        for person in (*others, *last):
            if person.gender is wanted:
                return person
        named = [p for p in self._named_before(chapter, offset, here.paragraph) if fits(p)]
        sure = [p for p in named if p.gender is wanted]
        return next(iter((*sure, *others, *last, *named)), None)

    def _named_before(
        self, chapter: Chapter, offset: int, paragraph: int, *, reach: int = _REACH
    ) -> list[Person]:
        """People the narrator named before ``offset``, as in ``_named_in``."""
        first = max(0, _position(chapter, paragraph) - reach)
        return self._named_in(self._narration[chapter.paragraphs[first].start : offset])

    def _named_in(self, text: str) -> list[Person]:
        """People in ``text``, nearest sentence first, its subject before others."""
        found: dict[str, Person] = {}
        for sentence in reversed(sentences(text)):
            for _, _, person in self._directory.mentions(sentence):
                found.setdefault(person.id, person)
        return list(found.values())

    def _story_since(self, chapter: Chapter, paragraph: int) -> str:
        """What the narrator told between the last line and this paragraph, if more than a tag."""
        position = _position(chapter, paragraph)
        if position == 0:
            return ""
        before = chapter.paragraphs[position - 1]
        told = self._narration[before.start : before.end].rstrip()
        spoken_until = max((m.end() for m in re.finditer(r"\s{2,}", told)), default=0)
        tail = told[spoken_until:]
        return tail if len(tail.split()) > _LONGEST_TAG else ""

    def _addressed(self, speech: str) -> set[str]:
        """People the line speaks to: "Well, Cecil, if you won't go back"."""
        found: set[str] = set()
        for start, end, person in self._directory.mentions(speech):
            lead = _BEFORE_ADDRESS.search(speech[:start])
            follow = _AFTER_ADDRESS.match(speech[end:])
            # A line that is nothing but a name and a full stop answers "Who?".
            is_answer = not speech[:start].strip("“”\"‘’' ") and speech[end:].startswith(".")
            if lead and follow and not is_answer:
                found.add(person.id)
        return found

    # --- Turn taking ---------------------------------------------------------------------

    def _talking(self, paragraph: int, turns: list[_Turn]) -> list[Person]:
        """Who has been talking, latest first, as long as the conversation has not lapsed."""
        found: list[Person] = []
        latest = paragraph
        for turn in reversed(turns[-_MEMORY:]):
            if latest - turn.paragraph > _LARGEST_GAP + 1:
                break
            latest = turn.paragraph
            person = self._directory.get(turn.speaker)
            if person is not None and person not in found:
                found.append(person)
        return found

    def _whose_turn(self, paragraph: int, text: str, turns: list[_Turn]) -> Guess:
        """Nobody is named: people take turns, and nobody speaks to themselves."""
        talking = self._talking(paragraph, turns)
        addressed = self._addressed(text)
        if not talking:
            return Guess()
        previous, others = talking[0], [p for p in talking[1:] if p.id not in addressed]
        spoken_to = self._addressed(turns[-1].text) - {previous.id} - addressed
        if len(spoken_to) == 1:
            return Guess(spoken_to.pop(), 0.65)
        if others:
            return Guess(others[0].id, 0.6 if len(others) == 1 else 0.5)
        return Guess()

    def _look_back(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        waiting: list[list[int]],
        guesses: list[Guess | None],
    ) -> None:
        """Lines at the start of a conversation: the first names may come after them."""
        for spoken in reversed(waiting):
            here = pieces[spoken[-1]].paragraph
            upcoming: list[str] = []
            for piece, guess in zip(pieces, guesses, strict=True):
                if guess is None or not here < piece.paragraph <= here + 2 * (_LARGEST_GAP + 1):
                    continue
                if not upcoming or upcoming[-1] != guess.speaker:
                    upcoming.append(guess.speaker)
            text = " ".join(_text(chapter, pieces[i]) for i in spoken)
            addressed = self._addressed(text)
            choices = [s for s in upcoming[1:2] if s not in addressed and s != UNKNOWN_ID]
            if choices:
                for i in spoken:
                    guesses[i] = Guess(choices[0], 0.45)


def _without_speech(chapter: Chapter, pieces: Sequence[Piece]) -> str:
    text = list(chapter.text)
    for piece in pieces:
        if piece.is_spoken:
            text[piece.start : piece.end] = " " * (piece.end - piece.start)
    return "".join(text)


def _text(chapter: Chapter, piece: Piece) -> str:
    return chapter.text[piece.start : piece.end]


def _position(chapter: Chapter, paragraph: int) -> int:
    return next(i for i, p in enumerate(chapter.paragraphs) if p.index == paragraph)
