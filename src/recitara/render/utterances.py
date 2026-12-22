"""Turns the script into utterances: stretches a speech engine can say well in one go.

Too short and every sentence sounds like the first; too long and engines start to skip
words. Utterances are again offsets into the chapter, never text of their own.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.cast import NARRATOR_ID
from recitara.domain.delivery import Delivery
from recitara.domain.script import ChapterScript, CoverageError, Segment, SegmentKind
from recitara.domain.settings import CastMode, ProductionSettings
from recitara.render.sentences import Length, line_cuts, pieces, sentence_cuts, split_long
from recitara.render.style import directed

_SHORT = 70
"""A sentence shorter than this is spoken together with a neighbour."""
_COMFORTABLE = 260
"""Sentences are not joined beyond this: long takes are more likely to go wrong."""


@dataclass(frozen=True, slots=True)
class Part:
    """The share of one segment in an utterance."""

    segment_id: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Utterance:
    """One take: a stretch of the chapter, spoken by one voice in one manner."""

    id: str
    parts: tuple[Part, ...]
    paragraph: int
    kind: SegmentKind
    speaker: str
    delivery: Delivery
    take: int = 0
    """How often the user asked for another recording of this."""

    @property
    def start(self) -> int:
        """First character, as an offset into the chapter."""
        return self.parts[0].start

    @property
    def end(self) -> int:
        """End of the last character."""
        return self.parts[-1].end

    @property
    def segment_ids(self) -> tuple[str, ...]:
        """The segments it covers, wholly or in part."""
        return tuple(part.segment_id for part in self.parts)


def plan_utterances(
    chapter: Chapter,
    script: ChapterScript,
    settings: ProductionSettings,
    *,
    max_chars: int,
    spoken_length: Length = len,
) -> list[Utterance]:
    """Divide the whole script into utterances, in order.

    ``spoken_length`` measures text as the engine will get it, since "1891" is short on
    the page and long in the mouth.
    """
    single = settings.cast_mode is CastMode.SINGLE_READER
    planned: list[Utterance] = []
    for run in _runs(script.segments, settings):
        first = run[0]
        start = first.start
        text = chapter.slice(start, run[-1].end)
        verse = chapter.paragraph_at(start).kind is ParagraphKind.VERSE
        cuts = line_cuts(text) if verse else sentence_cuts(text)
        sentences = [
            piece
            for part in pieces(text, cuts)
            for piece in split_long(part, max_chars, spoken_length)
        ]
        for number, piece in enumerate(_packed(sentences, max_chars, spoken_length, verse=verse)):
            planned.append(
                Utterance(
                    id=f"{first.id}-u{number}",
                    parts=_parts(run, start, start + len(piece)),
                    paragraph=first.paragraph,
                    kind=first.kind,
                    speaker=NARRATOR_ID if single else first.speaker,
                    delivery=directed(first, settings),
                    take=sum(segment.take for segment in run),
                )
            )
            start += len(piece)
    verify_utterances(script, planned)
    return planned


def verify_utterances(script: ChapterScript, utterances: Sequence[Utterance]) -> None:
    """Raise ``CoverageError`` unless the utterances say every segment exactly once."""
    said = [part for utterance in utterances for part in utterance.parts]
    at = 0
    for segment in script.segments:
        position = segment.start
        while at < len(said) and said[at].segment_id == segment.id:
            if said[at].start != position:
                raise CoverageError(f"utterances skip or repeat text at offset {position}")
            position = said[at].end
            at += 1
        if position != segment.end:
            raise CoverageError(f"segment {segment.id} is not completely spoken")
    if at != len(said):
        raise CoverageError(f"unexpected utterance for segment {said[at].segment_id}")


def _runs(segments: Sequence[Segment], settings: ProductionSettings) -> list[list[Segment]]:
    """Group neighbouring segments that one voice can say in one breath."""
    runs: list[list[Segment]] = []
    for segment in segments:
        if runs and _continues(runs[-1][-1], segment, settings):
            runs[-1].append(segment)
        else:
            runs.append([segment])
    return runs


def _continues(before: Segment, after: Segment, settings: ProductionSettings) -> bool:
    if before.paragraph != after.paragraph:
        return False
    if directed(before, settings) != directed(after, settings):
        return False
    if settings.cast_mode is CastMode.SINGLE_READER:
        # One person reading aloud does not stop for quotation marks.
        return SegmentKind.HEADING not in (before.kind, after.kind)
    return before.kind == after.kind and before.speaker == after.speaker


def _packed(
    sentences: Sequence[str], limit: int, length: Callable[[str], int], *, verse: bool
) -> list[str]:
    """Join short sentences with their neighbours. Pieces without words always join."""
    packed: list[str] = []
    for sentence in sentences:
        if packed:
            joined = packed[-1] + sentence
            wordless = not has_words(sentence) or not has_words(packed[-1])
            short = min(len(packed[-1]), len(sentence)) < _SHORT and not verse
            if wordless or (short and length(joined) <= min(limit, _COMFORTABLE)):
                packed[-1] = joined
                continue
        packed.append(sentence)
    return packed


def has_words(text: str) -> bool:
    """Whether there is anything to pronounce."""
    return any(character.isalnum() for character in text)


def _parts(run: Sequence[Segment], start: int, end: int) -> tuple[Part, ...]:
    return tuple(
        Part(s.id, max(start, s.start), min(end, s.end))
        for s in run
        if s.start < end and s.end > start
    )
