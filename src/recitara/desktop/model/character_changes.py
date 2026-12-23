"""What the user can do to a character, each as a function from the one before to the one after.

A change is worked out twice: at once for the screen, and again when it is sent, on whatever the
changes in front of it have led to. A character sent with an outdated voice would count as one
whose voice was chosen by hand.
"""

from collections.abc import Callable, Sequence

from recitara.desktop.model.phases import with_phase
from recitara.desktop.model.voice_editing import changed_design
from recitara.domain.cast import Cast, Character, CharacterRole, VoicePhase
from recitara.domain.voice import VoiceDesign

Change = Callable[[Character], Character]


def in_cast(cast: Cast, character: str, change: Change) -> Cast:
    """Return the cast with one of its characters changed, if they are still in it."""
    before = cast.get(character)
    return cast.replace(change(before)) if before else cast


def _design(phase: int | None, change: Callable[[VoiceDesign], VoiceDesign]) -> Change:
    """Change the voice of one stretch of the book, or the usual one for ``None``."""

    def apply(character: Character) -> Character:
        if phase is None:
            return character.model_copy(update={"design": change(character.design)})
        phases = tuple(
            p.model_copy(update={"design": change(p.design)}) if n == phase else p
            for n, p in enumerate(character.phases)
        )
        return character.model_copy(update={"phases": phases})

    return apply


def set_attribute(phase: int | None, attribute: str, value: object) -> Change:
    """Decide one attribute of a voice."""
    return _design(phase, lambda design: changed_design(design, attribute, value))


def describe(phase: int | None, words: str) -> Change:
    """Describe a voice in words, for engines that make one from a description."""
    return _design(phase, lambda design: design.model_copy(update={"description": words}))


def rename(name: str, aliases: str, role: CharacterRole) -> Change:
    """Correct who somebody is. ``aliases`` has one on each line."""
    others = tuple(dict.fromkeys(alias.strip() for alias in aliases.split("\n") if alias.strip()))
    return lambda c: c.model_copy(
        update={"name": name.strip() or c.name, "aliases": others, "role": role}
    )


def lock(locked: bool) -> Change:
    """Keep a voice whatever happens, or not any longer."""
    return lambda c: c.model_copy(update={"voice_locked": locked})


def reuse(wanted: bool) -> Change:
    """Take a voice along to the next book, or not."""
    return lambda c: c.model_copy(update={"reuse_voice": wanted})


def add_phase(phase: VoicePhase) -> Change:
    """Let a voice change somewhere in the book."""
    return lambda c: c.model_copy(update={"phases": with_phase(c.phases, phase)})


def change_phase(index: int, **changes: object) -> Change:
    """Rename or move such a change."""

    def apply(character: Character) -> Character:
        if index >= len(character.phases):
            return character  # It was removed in the meantime.
        phase = character.phases[index].model_copy(update=changes)
        return character.model_copy(update={"phases": with_phase(character.phases, phase, index)})

    return apply


def remove_phase(index: int) -> Change:
    """Let the voice stay as it was before."""
    return lambda c: c.model_copy(
        update={"phases": tuple(p for n, p in enumerate(c.phases) if n != index)}
    )


def place_of_phase(phases: Sequence[VoicePhase], phase: VoicePhase) -> int:
    """Return where a phase went when the others were put in order."""
    return next((n for n, p in enumerate(phases) if p == phase), 0)
