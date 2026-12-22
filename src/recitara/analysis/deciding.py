"""Pass 2, second half: whom to believe, the model or the rules.

Where the text names the speaker outright, the text decides. Those lines are also an
examination: a model that gets them wrong is not believed about the others either.
"""

from collections.abc import Mapping, Sequence

from recitara.analysis.answers import LineKind, LineNote
from recitara.analysis.evidence import locate
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.delivery import delivery_of
from recitara.analysis.rules.speakers import Guess
from recitara.analysis.segmentation import Piece, to_segments
from recitara.domain.book import Chapter
from recitara.domain.cast import UNKNOWN_ID
from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.evidence import Basis
from recitara.domain.script import Segment, SegmentKind

_ENOUGH_QUESTIONS = 5
_PASS_MARK = 0.8
_SURE_ENOUGH = 0.95
"""The most confidence a model gets for a speaker the text does not name."""


class Decision:
    """Turns labels and guesses into segments, and keeps an eye on the model's record."""

    def __init__(self, index: BookIndex) -> None:
        self._index = index
        self._asked = 0
        self._right = 0
        self.problems: list[str] = []
        """Chapters in which the model was not believed, for the user to know."""

    def decide(
        self,
        chapter: Chapter,
        pieces: Sequence[Piece],
        guesses: Sequence[Guess | None],
        labels: Mapping[int, LineNote],
    ) -> tuple[Segment, ...]:
        """Speaker, kind and delivery for every piece."""
        if not self._passes(chapter, guesses, labels):
            labels = _only_where_rules_fail(guesses, labels)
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

    def _passes(
        self, chapter: Chapter, guesses: Sequence[Guess | None], labels: Mapping[int, LineNote]
    ) -> bool:
        """Compare the model with what the text says outright, over the book so far."""
        for number, note in labels.items():
            guess = guesses[number]
            if guess and guess.is_certain and guess.tag and guess.tag.subject != "I":
                self._asked += 1
                self._right += note.speaker == guess.speaker
        if self._asked < _ENOUGH_QUESTIONS or self._right >= _PASS_MARK * self._asked:
            return True
        self.problems.append(
            f"Chapter {chapter.index + 1}: the model got only {self._right} of {self._asked} "
            "speakers right that the text names, so the rules decided about the others too. "
            "A larger model will do better."
        )
        return False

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
            claimed = min(_share(note.confidence), _SURE_ENOUGH)
            if note.speaker == guess.speaker:
                confidence = max(confidence, claimed)
            else:
                speaker, basis, confidence = note.speaker, Basis.INFERRED, claimed
        by_rule = delivery_of(chapter, chapter.text[piece.start : piece.end], guess, self._index)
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


def _only_where_rules_fail(
    guesses: Sequence[Guess | None], labels: Mapping[int, LineNote]
) -> dict[int, LineNote]:
    """Of a model that is not believed, keep the speakers nobody else can name."""
    return {
        number: LineNote(number=number, speaker=note.speaker, confidence=0.3)
        for number, note in labels.items()
        if (guess := guesses[number]) is not None and guess.speaker == UNKNOWN_ID
    }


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


def _share(value: float) -> float:
    return min(max(value, 0.0), 1.0)
