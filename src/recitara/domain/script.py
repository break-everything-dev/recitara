"""The script: who says which characters of the text, how, and what is heard around it.

Segments point into ``Chapter.text``; they never carry text of their own. A language
model labels segments but has no way to add, drop or alter a word.
"""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.cast import NARRATOR_ID
from recitara.domain.delivery import Delivery
from recitara.domain.evidence import Basis, Evidence


class SegmentKind(StrEnum):
    """What a stretch of text is."""

    HEADING = "heading"
    NARRATION = "narration"
    DIALOGUE = "dialogue"
    THOUGHT = "thought"


class Segment(Model):
    """A stretch of one paragraph spoken by one voice in one manner."""

    id: str = Field(description="Stable within the book: c<chapter>-p<paragraph>-s<n>")
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    paragraph: int = Field(ge=0)
    kind: SegmentKind
    speaker: str = NARRATOR_ID
    speaker_basis: Basis = Basis.DEFAULT
    speaker_confidence: float = Field(default=1.0, ge=0, le=1)
    delivery: Delivery = Delivery()
    take: int = Field(
        default=0,
        ge=0,
        description="Raise it to have the line recorded afresh, when it is right but not good",
    )


class Room(StrEnum):
    """The acoustic space a scene takes place in."""

    NONE = "none"
    SMALL_ROOM = "small_room"
    LARGE_ROOM = "large_room"
    HALL = "hall"
    CHURCH = "church"
    CAVE = "cave"
    OUTDOORS = "outdoors"


class Ambience(Model):
    """A background sound that runs for a whole scene."""

    sound: str = Field(description="Plain words, resolved by the sound library: 'forest wind'")
    level: float | None = Field(
        default=None, ge=0, le=1, description="Overrides the production's bed level"
    )
    basis: Basis = Basis.INFERRED
    reason: str = ""
    evidence: tuple[Evidence, ...] = ()


class Scene(Model):
    """A run of paragraphs in one place, with one atmosphere."""

    id: str
    first_paragraph: int = Field(ge=0)
    last_paragraph: int = Field(ge=0, description="Inclusive")
    setting: str = ""
    mood: str = ""
    room: Room = Room.NONE
    ambience: tuple[Ambience, ...] = ()


class SoundCue(Model):
    """A sound the text itself mentions, brought forward at that moment.

    If the same sound is already in the scene's ambience, the bed swells to the cue level
    and settles back. Otherwise the sound is played once over the voice.
    """

    id: str
    at: int = Field(ge=0, description="Character offset where the text mentions it")
    until: int = Field(ge=0, description="End of the mention")
    sound: str
    level: float | None = Field(
        default=None, ge=0, le=1, description="Overrides the production's cue level"
    )
    basis: Basis = Basis.DOCUMENTED
    reason: str = ""
    evidence: tuple[Evidence, ...] = ()


class ChapterScript(Model):
    """Everything needed to perform one chapter."""

    chapter: int = Field(ge=0)
    segments: tuple[Segment, ...]
    scenes: tuple[Scene, ...] = ()
    cues: tuple[SoundCue, ...] = ()
    sounds_edited: bool = Field(
        default=False,
        description="True once the user changed a scene or a sound; a new analysis then keeps "
        "all scenes and cues of this chapter",
    )


class CoverageError(ValueError):
    """The script does not cover the text exactly once."""


def verify_coverage(chapter: Chapter, script: ChapterScript) -> None:
    """Raise ``CoverageError`` unless every readable character is spoken exactly once.

    This is the guardian of the verbatim promise. It runs after every change to a script
    and again right before rendering. Only whitespace and scene-break paragraphs may fall
    outside a segment.
    """
    if script.chapter != chapter.index:
        raise CoverageError(f"script is for chapter {script.chapter}, not {chapter.index}")
    silent = [(p.start, p.end) for p in chapter.paragraphs if p.kind is ParagraphKind.BREAK]
    position = 0

    def check_gap(start: int, end: int) -> None:
        for offset in range(start, end):
            if chapter.text[offset].isspace() or any(a <= offset < b for a, b in silent):
                continue
            missing = chapter.text[offset : min(end, offset + 40)].splitlines()[0]
            raise CoverageError(f"text at offset {offset} is not spoken: {missing!r}")

    for segment in script.segments:
        if segment.start < position:
            raise CoverageError(f"segment {segment.id} repeats text at offset {segment.start}")
        if segment.end <= segment.start:
            raise CoverageError(f"segment {segment.id} is empty")
        if segment.end > len(chapter.text):
            raise CoverageError(f"segment {segment.id} runs past the end of the chapter")
        check_gap(position, segment.start)
        position = segment.end
    check_gap(position, len(chapter.text))
