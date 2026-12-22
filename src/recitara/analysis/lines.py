"""Pass 2: who speaks each line, and how.

The model labels numbered pieces. Whatever it leaves out, gets wrong or makes up is filled
in by the rules (see ``deciding``).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from recitara.analysis.answers import LineNote, LineNotes, NewSpeaker, Sex
from recitara.analysis.deciding import Decision
from recitara.analysis.names import gender_of_name, is_plural, slug
from recitara.analysis.passages import BookIndex, estimate_tokens, in_chunks, share_context
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.analysis.rules.directory import Directory
from recitara.analysis.rules.speakers import SpeakerRules
from recitara.analysis.segmentation import Piece
from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.script import Segment
from recitara.domain.voice import Gender, VoiceDesign
from recitara.ports import UnusableAnswerError

_MOST_TEXT = 6_000
_MOST_ANSWER = 12_000
_ANSWER_TOKENS_PER_LINE = 110
_EARLIER = 4
"""Lines before a part that are shown so that the model knows who was talking."""
_SURE_ENOUGH = 0.95
_CAST_SHARE = 5
"""The cast list may take one part in this many of the context window."""


@dataclass(slots=True)
class _Group:
    """The pieces of one paragraph with their numbers in the chapter."""

    paragraph: int
    numbers: list[int] = field(default_factory=list)


class LineReader:
    """Labels chapters one after another, adding speakers to the cast as they turn up."""

    def __init__(self, title: str, cast: Cast, index: BookIndex, questions: Questions) -> None:
        self._title = title
        self._index = index
        self._questions = questions
        self.cast = cast
        self._sheet = _cast_sheet(cast, questions.context_tokens // _CAST_SHARE)
        """Fixed for the whole book, so that services can cache the instructions."""
        self._met_here: list[Character] = []
        """Newcomers of this chapter. Those of others are not mentioned, so that a question
        does not depend on which chapters were read before it."""
        system = load_prompt("lines").system.template + self._sheet
        self._budget = share_context(
            questions.context_tokens, system, most_text=_MOST_TEXT, most_answer=_MOST_ANSWER
        )
        self._decision = Decision(index)
        self._skipped: list[str] = []

    @property
    def problems(self) -> list[str]:
        """Stretches where the model did not answer or was not believed, for the user."""
        return [*self._skipped, *self._decision.problems]

    def read(
        self, chapter: Chapter, pieces: Sequence[Piece], tick: Callable[[str], None]
    ) -> tuple[Segment, ...]:
        """Speaker, kind and delivery for every piece of a chapter.

        ``tick`` is called before every question, so that the user can watch and stop.
        """
        self._met_here = []
        storyteller = self.cast.narrator_is or NARRATOR_ID
        guesses = SpeakerRules(Directory.of(self.cast), storyteller=storyteller).attribute(
            chapter, pieces
        )
        groups = _by_paragraph(pieces)
        share = self._budget.text_tokens * _ANSWER_TOKENS_PER_LINE // self._budget.answer_tokens

        def size(group: _Group) -> int:
            spoken = sum(pieces[n].is_spoken for n in group.numbers)
            shown = estimate_tokens("\n".join(_show(chapter, pieces, n) for n in group.numbers))
            return max(shown, spoken * share)

        labels: dict[int, LineNote] = {}

        def ask(part: list[_Group]) -> None:
            labels.update(self._ask(chapter, pieces, part, labels))

        def give_up(part: list[_Group], error: UnusableAnswerError) -> None:
            self._skipped.append(
                f"Chapter {chapter.index + 1}, paragraphs {part[0].paragraph + 1} to "
                f"{part[-1].paragraph + 1} were read by rule: {error}"
            )

        for part in in_chunks(groups, size, self._budget.text_tokens):
            tick(f"lines from paragraph {part[0].paragraph + 1}")
            if any(pieces[n].is_spoken for group in part for n in group.numbers) or len(part) > 1:
                in_parts(part, ask, give_up)
        return self._decision.decide(chapter, pieces, guesses, labels)

    # --- Asking --------------------------------------------------------------------------

    def _ask(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        part: list[_Group],
        labels: dict[int, LineNote],
    ) -> dict[int, LineNote]:
        numbers = [n for group in part for n in group.numbers]
        spoken = [n for n in numbers if pieces[n].is_spoken]
        shown = [
            f"(earlier) {labels[n].speaker or 'unknown'}: {_words(chapter, pieces[n])}"
            for n in sorted(labels)
            if n < numbers[0] and pieces[n].is_spoken
        ][-_EARLIER:]
        for group in part:
            shown.append(f"[{group.paragraph}]")
            shown += [_show(chapter, pieces, n) for n in group.numbers]
        newcomers = "".join(f"\n{_cast_line(character)}" for character in self._met_here)
        answer = self._questions.ask(
            "lines",
            LineNotes,
            max_output_tokens=self._budget.answer_tokens,
            title=self._title,
            cast=self._sheet,
            chapter=chapter.title or str(chapter.index + 1),
            newcomers=f"Also in the cast by now:{newcomers}\n" if newcomers else "",
            pieces="\n".join(shown),
            numbers=", ".join(map(str, spoken)) or "none here, so only TEXT that needs it",
        )
        ids = self._welcome(answer.new_speakers)
        directory = Directory.of(self.cast)
        accepted: dict[int, LineNote] = {}
        for note in answer.lines:
            if note.number in numbers:
                speaker = self._speaker_id(note.speaker, ids, directory)
                accepted.setdefault(note.number, note.model_copy(update={"speaker": speaker}))
        return accepted

    def _speaker_id(self, name: str, ids: dict[str, str], directory: Directory) -> str:
        """Turn whatever the model wrote into an id of the cast, or into nothing."""
        name = name.strip()
        if name == NARRATOR_ID or self.cast.get(name) is not None:
            return name
        if name.lower() in ids:
            return ids[name.lower()]
        found = directory.find(name) or directory.find(name.replace("-", " "))
        return found.id if found else ""

    def _welcome(self, new_speakers: Sequence[NewSpeaker]) -> dict[str, str]:
        """Add people nobody noticed before, and return the ids behind the names used."""
        ids: dict[str, str] = {}
        for new in new_speakers:
            if not new.name:
                continue
            known = Directory.of(self.cast).find(new.name)
            if known is None and new.name.lower() != NARRATOR_ID:
                character = _minor(new, {c.id for c in self.cast.characters})
                self.cast = self.cast.replace(character)
                self._met_here.append(character)
                ids[new.name.lower()] = ids[character.id] = character.id
            elif known is not None:
                ids[new.name.lower()] = known.id
        return ids


def _minor(new: NewSpeaker, taken: set[str]) -> Character:
    """A small part, with the little that is known about it."""
    default = VoiceDesign()
    is_group = new.is_group or is_plural(new.name)
    gender = gender_of_name(new.name) or (
        None if new.gender is Sex.UNKNOWN else Gender(new.gender.value)
    )
    reason = f"From the line itself: {new.about or new.name}."
    design = default.model_copy(
        update={
            "gender": Attributed(value=gender, basis=Basis.INFERRED, confidence=0.7, reason=reason)
            if gender and not is_group
            else default.gender,
            "age": Attributed(value=new.age, basis=Basis.INFERRED, confidence=0.5, reason=reason)
            if 1 <= new.age <= 120
            else default.age,
        }
    )
    return Character(
        id=slug(new.name, taken),
        name=new.name[:1].upper() + new.name[1:],
        role=CharacterRole.GROUP if is_group else CharacterRole.MINOR,
        summary=new.about,
        design=design,
    )


# --- What the model gets to see ------------------------------------------------------------


def _cast_sheet(cast: Cast, limit: int) -> str:
    """The cast, main characters first, as far as it fits."""
    order = list(CharacterRole)
    lines: list[str] = []
    for character in sorted(cast.characters, key=lambda c: order.index(c.role)):
        line = _cast_line(character)
        limit -= estimate_tokens(line)
        if limit < 0:
            break
        lines.append(line)
    return "\n".join(lines)


def _cast_line(character: Character) -> str:
    if character.id == NARRATOR_ID:
        return f"- {NARRATOR_ID}: the narrator, who reads everything that nobody says"
    names = "; ".join((character.name, *character.aliases[:6]))
    design = character.design
    facts = [
        "several people" if character.role is CharacterRole.GROUP else design.gender.value.value
    ]
    if design.age.basis is not Basis.DEFAULT:
        facts.append(f"about {design.age.value}")
    summary = f"; {character.summary}" if character.summary else ""
    return f"- {character.id}: {names}; {', '.join(facts)}{summary}"


def _by_paragraph(pieces: Sequence[Piece]) -> list[_Group]:
    groups: list[_Group] = []
    for number, piece in enumerate(pieces):
        if not groups or groups[-1].paragraph != piece.paragraph:
            groups.append(_Group(piece.paragraph))
        groups[-1].numbers.append(number)
    return groups


def _show(chapter: Chapter, pieces: Sequence[Piece], number: int) -> str:
    label = "SPEECH" if pieces[number].is_spoken else "TEXT"
    return f"{number} {label} {_words(chapter, pieces[number])}"


def _words(chapter: Chapter, piece: Piece) -> str:
    return " ".join(chapter.text[piece.start : piece.end].split())
