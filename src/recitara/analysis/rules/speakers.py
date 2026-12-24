"""Works out who says each line from the words around it, as a careful reader would."""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import groupby

from recitara.analysis.names import (
    gender_of_name,
    introduces_somebody,
    is_generic,
    parse_name,
)
from recitara.analysis.rules.directory import Directory, Person
from recitara.analysis.rules.situation import GENDER_OF, LARGEST_GAP, Situation, Turn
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

    def carried_on(self) -> "Guess":
        """The same speaker for a neighbouring line that has no tag of its own."""
        return Guess(self.speaker, self.confidence * 0.95, self.basis)


class SpeakerRules:
    """Attributes the speech of one book, chapter by chapter."""

    def __init__(
        self, directory: Directory, *, storyteller: str = NARRATOR_ID, may_add: bool = False
    ) -> None:
        self._directory = directory
        self._storyteller = storyteller
        """Who "I" is."""
        self._may_add = may_add
        """Whether to enter people nobody has a name for, such as "a porter"."""
        self._passers_by: dict[str, Person] = {}
        """Those who came in as "a boy" and stayed "the boy", by that noun."""

    def attribute(self, chapter: Chapter, pieces: Sequence[Piece]) -> list[Guess | None]:
        """One guess per piece; ``None`` for narration and headings."""
        for person in self._passers_by.values():  # "the boy" of the next chapter may be Tom
            self._directory.send_away(person)
        reading = _ChapterReading(
            self._directory, self._storyteller, self._may_add, self._passers_by, chapter, pieces
        )
        return reading.run()


class _ChapterReading:
    def __init__(
        self,
        directory: Directory,
        storyteller: str,
        may_add: bool,
        passers_by: dict[str, Person],
        chapter: Chapter,
        pieces: Sequence[Piece],
    ) -> None:
        self._directory = directory
        self._storyteller = storyteller
        self._may_add = may_add
        self._passers_by = passers_by
        self._chapter = chapter
        self._pieces = pieces
        self._now = Situation(directory, chapter, pieces)
        self._guesses: list[Guess | None] = [None] * len(pieces)
        self._nameless: dict[int, tuple[Tag, int]] = {}
        """Tags that do not say who speaks, but how: "she panted" with no woman in sight."""

    def run(self) -> list[Guess | None]:
        waiting: list[list[int]] = []
        numbers = range(len(self._pieces))
        for paragraph, group in groupby(numbers, key=lambda n: self._pieces[n].paragraph):
            members = list(group)
            spoken = [n for n in members if self._pieces[n].is_spoken]
            if not spoken:
                continue
            self._read_paragraph(members, spoken)
            speech = " ".join(self._text(n) for n in spoken)
            last = self._guesses[spoken[-1]]
            if last is None:
                last = self._whose_turn(paragraph, speech)
                for n in spoken:
                    self._guesses[n] = last
                if last.speaker == UNKNOWN_ID:
                    waiting.append(spoken)
            self._now.turns.append(Turn(paragraph, last.speaker, speech))
        for spoken in reversed(waiting):
            self._look_ahead(spoken)
        for n, (tag, offset) in self._nameless.items():
            guess = self._guesses[n]
            if guess is not None and guess.tag is None:
                self._guesses[n] = replace(guess, tag=tag, tag_offset=offset)
        return self._guesses

    def _text(self, number: int) -> str:
        piece = self._pieces[number]
        return self._chapter.text[piece.start : piece.end]

    # --- One paragraph -------------------------------------------------------------------

    def _read_paragraph(self, members: list[int], spoken: list[int]) -> None:
        """One paragraph has one speaker, unless a tag says otherwise."""
        previous: Guess | None = None
        for n in spoken:
            guess = self._from_tags(n, previous)
            if guess is None and self._pieces[n].continues and self._now.turns:
                guess = Guess(self._now.turns[-1].speaker, 0.9)
            if guess is None and previous is not None:
                guess = previous.carried_on()
            self._guesses[n] = previous = guess
        found = next((g for n in spoken if (g := self._guesses[n]) is not None), None)
        found = found or self._from_action(members)
        if found is not None:
            for n in spoken:
                self._guesses[n] = self._guesses[n] or found.carried_on()

    def _from_tags(self, n: int, previous: Guess | None) -> Guess | None:
        """Read "said Mrs. Otis" after the line, or "Mrs. Otis said" before it."""
        here = self._pieces[n]
        after = self._pieces[n + 1] if n + 1 < len(self._pieces) else None
        if after and after.paragraph == here.paragraph and after.kind is SegmentKind.NARRATION:
            tag = tag_after(self._text(n + 1))
            if tag and tag.subject:
                return self._from_tag(tag, after.start, n, previous)
            if tag and self._text(n + 1)[tag.start :].startswith(tag.verb):
                self._nameless[n] = (tag, after.start)  # “Who is there?” whispered a low voice.
        before = self._pieces[n - 1] if n else None
        if before is None or before.kind is not SegmentKind.NARRATION:
            return None
        if previous and previous.tag and previous.tag_offset == before.start:
            return previous  # the tag stands between two halves of one line
        text = self._text(n - 1)
        same_paragraph = before.paragraph == here.paragraph
        if same_paragraph or text.rstrip().endswith(":"):
            tag = tag_before(text)
            if tag and tag.subject:
                return self._from_tag(tag, before.start, n, previous)
        if not same_paragraph and _BREAKS_SILENCE.search(last := sentences(text)[-1]):
            person, _ = self._resolve(subject_of(last), before.end, n)
            return Guess(person, 0.8) if person else None
        return None

    def _from_tag(self, tag: Tag, offset: int, n: int, previous: Guess | None) -> Guess | None:
        if previous and (wanted := GENDER_OF.get(tag.subject.lower())):
            # "Yes," said Tom. "But," he went on: the same paragraph, the same Tom.
            speaker = self._directory.get(previous.speaker)
            if speaker is not None and speaker.gender in (wanted, None):
                return Guess(speaker.id, 0.9, previous.basis, tag=tag, tag_offset=offset)
        person, is_named = self._resolve(tag.subject, offset + tag.start, n, speaks=tag.is_direct)
        if person is None:
            self._nameless[n] = (tag, offset)
            return None
        certain = is_named and tag.is_direct
        confidence = (0.97 if certain else 0.9) if is_named else 0.8
        basis = Basis.DOCUMENTED if is_named else Basis.INFERRED
        return Guess(person, confidence, basis, certain, tag, offset)

    def _from_action(self, members: list[int]) -> Guess | None:
        """In ``Virginia blushed. “I cannot.”`` the one who acts is the one who speaks."""
        for n in members:
            if not self._pieces[n].is_spoken:
                subject = subject_of(self._text(n))
                person, is_named = self._resolve(subject, self._pieces[n].start, n)
                if person is not None:
                    return Guess(person, 0.65 if is_named else 0.5)
        return None

    def _resolve(
        self, subject: str, offset: int, n: int, *, speaks: bool = False
    ) -> tuple[str | None, bool]:
        """The id behind a subject, and whether the text names it rather than hinting."""
        if not subject:
            return None, False
        word = subject.lower()
        paragraph = self._pieces[n].paragraph
        speech = self._text(n) if self._pieces[n].is_spoken else ""
        if word == "i":
            return self._storyteller, True
        if word in PRONOUNS:
            person = self._now.behind_pronoun(word, offset, paragraph, speech)
            return (person.id if person else None), False
        found = self._directory.find(subject) or self._now.relative(
            subject, offset, paragraph, speech
        )
        if found is not None:
            return found.id, True
        if speaks and (passer_by := self._passer_by(subject, offset)):
            return passer_by.id, True
        if is_generic(subject) and (gender := gender_of_name(subject)):
            pronoun = "she" if gender is Gender.FEMALE else "he"
            if person := self._now.behind_pronoun(pronoun, offset, paragraph, speech):
                return person.id, False
        if parse_name(subject).noun == "child" and subject.lower().startswith("the "):
            # "The poor child" is somebody the reader knows, if only one can be meant.
            either = [
                person
                for pronoun in GENDER_OF
                if (person := self._now.behind_pronoun(pronoun, offset, paragraph, speech))
            ]
            if len({person.id for person in either}) == 1:
                return either[0].id, False
        if self._may_add and introduces_somebody(subject, speaks=speaks):
            return self._directory.add(subject).id, True
        return None, False

    def _passer_by(self, subject: str, offset: int) -> Person | None:
        """The boy who came in as "a boy", and whose name nobody ever tells."""
        noun = parse_name(subject).noun
        if (
            not self._may_add
            or not is_generic(subject)
            or not introduces_somebody(subject, speaks=True)
            or not self._now.is_newcomer(noun, offset)
        ):
            return None
        if noun in self._passers_by:
            self._directory.bring_back(self._passers_by[noun])
        else:
            self._passers_by[noun] = self._directory.add(subject)
        return self._passers_by[noun]

    # --- Nobody is named -------------------------------------------------------------------

    def _whose_turn(self, paragraph: int, speech: str) -> Guess:
        """People take turns, answer when spoken to, and do not speak to themselves."""
        talking = self._now.talking(paragraph)
        if not talking:
            return Guess()
        addressed = self._now.addressed(speech)
        spoken_to = self._now.addressed(self._now.turns[-1].text) - {talking[0].id} - addressed
        if len(spoken_to) == 1:
            return Guess(spoken_to.pop(), 0.65)
        others = [person for person in talking[1:] if person.id not in addressed]
        if others:
            return Guess(others[0].id, 0.6 if len(others) == 1 else 0.5)
        return Guess()

    def _look_ahead(self, spoken: list[int]) -> None:
        """At the start of a conversation the first name may come after the line.

        The next speaker answers this line, so it belongs to the one after that.
        """
        here = self._pieces[spoken[-1]].paragraph
        soon = (
            guess.speaker
            for piece, guess in zip(self._pieces, self._guesses, strict=True)
            if guess is not None and here < piece.paragraph <= here + 2 * LARGEST_GAP
        )
        upcoming = [speaker for speaker, _ in groupby(soon)]
        addressed = self._now.addressed(" ".join(self._text(n) for n in spoken))
        for speaker in upcoming[1:2]:
            if speaker not in addressed and speaker != UNKNOWN_ID:
                for n in spoken:
                    self._guesses[n] = Guess(speaker, 0.45)
