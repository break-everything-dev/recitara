"""Pass 2: who speaks each line, and how.

The model labels numbered pieces. Whatever it leaves out, gets wrong or makes up is filled
in by the rules, which also overrule it where the text names the speaker outright.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from recitara.analysis.answers import LineKind, LineNote, LineNotes, NewSpeaker, Sex
from recitara.analysis.evidence import locate
from recitara.analysis.names import gender_of_name, is_plural, slug
from recitara.analysis.passages import BookIndex, estimate_tokens, in_chunks, share_context
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.analysis.rules.delivery import delivery_of
from recitara.analysis.rules.directory import Directory
from recitara.analysis.rules.speakers import Guess, SpeakerRules
from recitara.analysis.segmentation import Piece, to_segments
from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.script import Segment, SegmentKind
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
        self._added: list[Character] = []
        system = load_prompt("lines").system.template + self._sheet
        self._budget = share_context(
            questions.context_tokens, system, most_text=_MOST_TEXT, most_answer=_MOST_ANSWER
        )
        self.problems: list[str] = []
        """Stretches that had to do without the model, for the user to know."""

    def read(
        self, chapter: Chapter, pieces: Sequence[Piece], tick: Callable[[str], None]
    ) -> tuple[Segment, ...]:
        """Speaker, kind and delivery for every piece of a chapter.

        ``tick`` is called before every question, so that the user can watch and stop.
        """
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
            self.problems.append(
                f"Chapter {chapter.index + 1}, paragraphs {part[0].paragraph + 1} to "
                f"{part[-1].paragraph + 1} were read by rule: {error}"
            )

        for part in in_chunks(groups, size, self._budget.text_tokens):
            tick(f"lines from paragraph {part[0].paragraph + 1}")
            if any(pieces[n].is_spoken for group in part for n in group.numbers) or len(part) > 1:
                in_parts(part, ask, give_up)
        return self._segments(chapter, pieces, guesses, labels)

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
        newcomers = "".join(f"\n{_cast_line(character)}" for character in self._added)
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
                self._added.append(character)
                ids[new.name.lower()] = ids[character.id] = character.id
            elif known is not None:
                ids[new.name.lower()] = known.id
        return ids

    # --- Deciding ------------------------------------------------------------------------

    def _segments(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        guesses: Sequence[Guess | None],
        labels: dict[int, LineNote],
    ) -> tuple[Segment, ...]:
        result: list[Segment] = []
        spoken_before: Segment | None = None
        for number, segment in enumerate(to_segments(chapter, pieces)):
            piece, note, guess = pieces[number], labels.get(number), guesses[number]
            if guess is None:
                update = self._narration(chapter, piece, note)
            elif note is not None and note.kind is LineKind.QUOTED and not guess.is_certain:
                update = {"kind": SegmentKind.NARRATION}
            else:
                update = self._speech(chapter, piece, note, guess)
                if piece.continues and spoken_before is not None and not guess.is_certain:
                    kept = ("speaker", "speaker_basis", "speaker_confidence")
                    update |= {name: getattr(spoken_before, name) for name in kept}
            segment = segment.model_copy(update=update)
            result.append(segment)
            if guess is not None:
                spoken_before = segment
        return tuple(result)

    def _narration(
        self, chapter: Chapter, piece: Piece, note: LineNote | None
    ) -> dict[str, object]:
        if note is None or piece.kind is SegmentKind.HEADING:
            return {}
        return {"delivery": self._delivery(chapter, piece, note)}

    def _speech(
        self, chapter: Chapter, piece: Piece, note: LineNote | None, guess: Guess
    ) -> dict[str, object]:
        speaker, basis, confidence = guess.speaker, guess.basis, guess.confidence
        if note is not None and note.speaker and not guess.is_certain:
            agrees = note.speaker == guess.speaker
            basis = guess.basis if agrees else Basis.INFERRED
            confidence = (
                max(confidence, _share(note.confidence))
                if agrees
                else min(_share(note.confidence), _SURE_ENOUGH)
            )
            speaker = note.speaker
        by_rule = delivery_of(chapter, _words(chapter, piece), guess, self._index)
        delivery = self._delivery(chapter, piece, note) if note is not None else by_rule
        if by_rule.basis is Basis.DOCUMENTED and delivery.basis is not Basis.DOCUMENTED:
            delivery = _completed(delivery, by_rule)
        is_thought = note is not None and note.kind is LineKind.THOUGHT
        return {
            "speaker": speaker,
            "speaker_basis": basis,
            "speaker_confidence": round(confidence, 2),
            "delivery": delivery,
            "kind": SegmentKind.THOUGHT if is_thought else piece.kind,
        }

    def _delivery(self, chapter: Chapter, piece: Piece, note: LineNote) -> Delivery:
        number = self._index.passage(chapter.index, piece.paragraph).number
        proof = locate(note.said_how, self._index, number) if note.said_how else None
        delivery = Delivery(
            emotion=note.emotion,
            intensity=_share(note.intensity),
            loudness=note.loudness,
            pace=min(max(note.pace, 0.6), 1.6),
            vocalisations=tuple(dict.fromkeys(note.vocalisations)),
            note=note.note,
            basis=Basis.DOCUMENTED if proof else Basis.INFERRED,
            evidence=(proof,) if proof else (),
        )
        # A neutral line needs no reason and no direction.
        plain = delivery.model_copy(update={"intensity": 0.5, "basis": Basis.DEFAULT})
        return Delivery() if plain == Delivery() else delivery


def _completed(delivery: Delivery, documented: Delivery) -> Delivery:
    """Keep the model's reading, but never against what the text says: "whispered"."""
    update: dict[str, object] = {"basis": Basis.DOCUMENTED, "evidence": documented.evidence}
    if documented.loudness is not Loudness.NORMAL:
        update["loudness"] = documented.loudness
    if delivery.emotion is Emotion.NEUTRAL:
        update |= {"emotion": documented.emotion, "intensity": documented.intensity}
    if not delivery.vocalisations:
        update["vocalisations"] = documented.vocalisations
    return delivery.model_copy(update=update)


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


def _share(value: float) -> float:
    return min(max(value, 0.0), 1.0)
