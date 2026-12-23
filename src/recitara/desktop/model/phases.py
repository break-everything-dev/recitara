"""Where in the book a voice changes, as stretches of a line from 0 to 1."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from recitara.contract.projects import ChapterInfo
from recitara.domain.cast import Character, VoicePhase
from recitara.domain.voice import EngineVoice, VoiceDesign


@dataclass(frozen=True)
class VoiceStretch:
    """A part of the book in which a character sounds the same."""

    phase: int | None
    """Position in ``character.phases``, or ``None`` for the voice before the first change."""
    label: str
    start: float
    end: float
    glide: bool
    """Whether the voice drifts into this stretch during the one before."""
    design: VoiceDesign


def chapter_start(chapters: Sequence[ChapterInfo], index: int) -> float:
    """Return how far into the book a chapter begins, by number of words."""
    total = sum(c.words for c in chapters) or 1
    return sum(c.words for c in chapters if c.index < index) / total


def _is_opening(phase: VoicePhase) -> bool:
    return phase.chapter == 0 and phase.paragraph == 0


def voice_stretches(character: Character, chapters: Sequence[ChapterInfo]) -> list[VoiceStretch]:
    """Return every stretch of a character's life, in the order of the book."""
    stretches = [
        VoiceStretch(
            phase=index,
            label=phase.label,
            start=0.0 if _is_opening(phase) else chapter_start(chapters, phase.chapter),
            end=1.0,
            glide=phase.glide,
            design=phase.design,
        )
        for index, phase in enumerate(character.phases)
    ]
    if not any(_is_opening(phase) for phase in character.phases):
        stretches.insert(0, VoiceStretch(None, "At first", 0.0, 1.0, False, character.design))
    ends = [stretch.start for stretch in stretches[1:]] + [1.0]
    return [replace(stretch, end=end) for stretch, end in zip(stretches, ends, strict=True)]


def first_heard(stretches: Sequence[VoiceStretch], chapters: Sequence[ChapterInfo]) -> int:
    """Return the position of the stretch to begin with when somebody asks for a voice.

    A stage of life often begins a few paragraphs into the first chapter, where the character
    appears. The voice "At first" is then not heard at all, and changing it would lead nowhere.
    """
    if len(chapters) < 2:
        return 0
    return next((n for n, stretch in enumerate(stretches) if stretch.end > stretch.start), 0)


_NARROWEST = 0.06


def as_drawn(stretches: Sequence[VoiceStretch]) -> list[tuple[float, float]]:
    """Return the beginning and width of every stretch on the screen.

    A voice that changes after a few paragraphs has a stretch of hardly any length before that.
    It still has to be wide enough to be seen and clicked.
    """
    widths = [max(_NARROWEST, stretch.end - stretch.start) for stretch in stretches]
    total = sum(widths)
    shares = [width / total for width in widths]
    return [(sum(shares[:n]), share) for n, share in enumerate(shares)]


def with_phase(
    phases: Sequence[VoicePhase], phase: VoicePhase, index: int | None = None
) -> tuple[VoicePhase, ...]:
    """Put a changed or new phase in its place: phases always follow the order of the book."""
    others = [p for position, p in enumerate(phases) if position != index]
    return tuple(sorted([*others, phase], key=lambda p: (p.chapter, p.paragraph)))


def later_phase(character: Character, chapters: Sequence[ChapterInfo]) -> VoicePhase:
    """Return a second voice for the later part of the book, to be adjusted by the user."""
    if character.phases:
        last = character.phases[-1]
        following = next((c for c in chapters if c.index > last.chapter), None)
        return VoicePhase(
            label="Later",
            chapter=following.index if following else last.chapter,
            paragraph=0 if following else last.paragraph + 1,
            design=last.design,
        )
    later = (c for c in chapters if chapter_start(chapters, c.index) >= 0.5)
    middle = next(later, chapters[-1] if chapters else None)
    return VoicePhase(
        label="Later",
        chapter=middle.index if middle else 0,
        paragraph=0 if middle else 1,
        design=character.design,
    )


def voice_of(character: Character, phase: int | None, engine: str) -> EngineVoice | None:
    """Return the voice somebody has on an engine in one stretch of the book."""
    phases = character.phases
    own = phases[phase].voices.get(engine) if phase is not None and phase < len(phases) else None
    return own or character.voices.get(engine)


def voice_label(character: Character, phase: int | None, engine: str) -> str:
    """Return what a voice is made of on an engine, e.g. "George 70 % + Lewis 30 %"."""
    voice = voice_of(character, phase, engine)
    return voice.label if voice else ""


class Outcome(StrEnum):
    """What a changed description has done to a voice."""

    NONE = ""
    NEW = "A new voice was chosen to fit the description."
    ADJUSTED = "The voice was adjusted to the description."
    SAME = "The same voice still fits best. You can ask for another."


def outcome(before: EngineVoice | None, after: EngineVoice | None) -> Outcome:
    """Compare a voice with the one before."""
    if before is None or after is None:
        return Outcome.NONE
    if before == after:
        return Outcome.SAME
    return Outcome.ADJUSTED if before.label == after.label else Outcome.NEW
