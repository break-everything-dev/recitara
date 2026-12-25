"""Words for rooms, sounds and how loud they are."""

import re
from enum import StrEnum
from typing import NamedTuple

from recitara.contract.wording.format import capitalise, percent
from recitara.desktop.model.prose import TextRange
from recitara.domain.script import Room, Scene
from recitara.domain.settings import ProductionSettings


class RoomWords(NamedTuple):
    """A room as a choice, and as something one hears."""

    choice: str
    heard: str


ROOMS = {
    Room.NONE: RoomWords("Nowhere in particular", ""),
    Room.SMALL_ROOM: RoomWords("A small room", "sounds like a small room"),
    Room.LARGE_ROOM: RoomWords("A large room", "sounds like a large room"),
    Room.HALL: RoomWords("A hall", "echoes like a hall"),
    Room.CHURCH: RoomWords("A church", "echoes like a church"),
    Room.CAVE: RoomWords("A cave", "echoes like a cave"),
    Room.OUTDOORS: RoomWords("Outdoors", "sounds like open air"),
}


def describe_atmosphere(scene: Scene) -> str:
    """Return "Sombre, comic. Sounds like a large room."."""
    parts = (scene.mood, ROOMS[scene.room].heard)
    return " ".join(f"{capitalise(words)}." for words in parts if words)


class SoundUse(StrEnum):
    """Where a sound plays."""

    BED = "bed"
    """Under a whole scene."""
    CUE = "cue"
    """Once, at the words that mention it."""


_MOST = {SoundUse.BED: 0.3, SoundUse.CUE: 1.0}
"""A background louder than this would no longer be one; single sounds use the whole range."""


def usual_level(settings: ProductionSettings, use: SoundUse) -> float:
    """Return how loud sounds of a kind are where nobody chose anything else."""
    soundscape = settings.soundscape
    return soundscape.bed_level if use is SoundUse.BED else soundscape.cue_level


def level_range(use: SoundUse, level: float) -> tuple[float, float]:
    """Return the end of the scale and its step."""
    return max(_MOST[use], level), 0.01 if use is SoundUse.BED else 0.05


def describe_level(level: float) -> str:
    """Return "35 %" or "silent"."""
    return "silent" if level == 0 else percent(level)


def level_note(level: float | None) -> str:
    """Return what to write next to a sound about its level; nothing if it is as everywhere."""
    if level is None:
        return ""
    return "Silent" if level == 0 else f"{percent(level)} here"


_WORD = re.compile(r"[^\W_](?:(?:[^\W_]|['’-])*[^\W_])?")


def words_of(text: str, where: TextRange) -> list[TextRange]:
    """Return the words of a stretch of text, as offsets into the whole."""
    return [TextRange(m.start(), m.end()) for m in _WORD.finditer(text, where.start, where.end)]


def whole_words(text: str, chosen: TextRange) -> TextRange | None:
    """Widen or narrow a stretch to the whole words it touches; ``None`` if it touches none."""
    start, end = chosen

    def is_letter(offset: int) -> bool:
        return 0 <= offset < len(text) and text[offset].isalnum()

    while is_letter(start) and is_letter(start - 1):
        start -= 1
    while is_letter(end - 1) and is_letter(end):
        end += 1
    words = words_of(text, TextRange(start, end))
    return TextRange(words[0].start, words[-1].end) if words else None
