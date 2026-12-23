"""Where in the book a voice changes, as stretches of a line from 0 to 1."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from recitara.contract.projects import ChapterInfo
from recitara.domain.cast import Character, VoicePhase
from recitara.domain.voice import VoiceDesign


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


def voice_label(character: Character, phase: int | None, engine: str) -> str:
    """Return what a voice is made of on an engine, e.g. "George 70 % + Lewis 30 %"."""
    phases = character.phases
    own = phases[phase].voices.get(engine) if phase is not None and phase < len(phases) else None
    voice = own or character.voices.get(engine)
    return voice.label if voice else ""
