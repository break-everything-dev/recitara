"""The character dictionary: who speaks, what we know about them, how they sound.

A cast is a document in its own right. It can be exported, handed to the next book in
a series and imported there.
"""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.evidence import Attributed
from recitara.domain.voice import EngineVoice, VoiceDesign

CAST_SCHEMA_VERSION = 1
NARRATOR_ID = "narrator"
UNKNOWN_ID = "unknown"


class CharacterRole(StrEnum):
    """How much of the listener's attention a character gets."""

    NARRATOR = "narrator"
    MAIN = "main"
    SUPPORTING = "supporting"
    MINOR = "minor"
    GROUP = "group"
    """Several people speaking together: 'the crowd', 'the twins'."""


class Trait(Model):
    """Something the book tells us, e.g. attribute 'speech style', value 'like an oracle'."""

    attribute: str
    detail: Attributed[str]


class VoicePhase(Model):
    """A stretch of the book during which a character sounds different.

    A phase starts at a paragraph and lasts until the next phase of the same character.
    ``design`` is complete, not a patch, so what you see is what you hear.
    """

    label: str
    chapter: int = Field(ge=0)
    paragraph: int = Field(ge=0)
    design: VoiceDesign
    glide: bool = Field(
        default=False,
        description="Move gradually from the previous phase to this one, reaching it here, "
        "instead of switching. For lives told from cradle to grave.",
    )
    voices: dict[str, EngineVoice] = Field(default_factory=dict, description="By engine id")


class Character(Model):
    """One entry in the dictionary."""

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str
    aliases: tuple[str, ...] = ()
    role: CharacterRole = CharacterRole.SUPPORTING
    summary: str = ""
    traits: tuple[Trait, ...] = ()
    design: VoiceDesign = VoiceDesign()
    voices: dict[str, EngineVoice] = Field(
        default_factory=dict, description="The voice this character uses, by engine id"
    )
    phases: tuple[VoicePhase, ...] = ()
    phases_edited: bool = Field(
        default=False,
        description="True once the user changed the stages of life; a new analysis keeps them",
    )
    reuse_voice: bool = Field(
        default=True,
        description="False means: when this cast is used for another book, keep the "
        "character but design a new voice",
    )
    voice_locked: bool = Field(
        default=False, description="True once the user picked the voice; recasting skips it"
    )
    line_count: int = 0


class SeriesWord(Model):
    """A name or an unusual word and its sound, which the next book of a series should keep."""

    written: str
    said: Attributed[str] = Field(description="In phonetic script; see ``domain.pronunciation``")


class Cast(Model):
    """Everyone who speaks in a book, or in a series."""

    schema_version: int = CAST_SCHEMA_VERSION
    title: str = ""
    series: str = ""
    characters: tuple[Character, ...] = ()
    words: tuple[SeriesWord, ...] = Field(
        default=(), description="How words are said that came with the cast of an earlier book"
    )
    narrator_is: str | None = Field(
        default=None,
        description="Id of the character telling the story, when it is told in the first "
        "person. The narration then uses that character's voice.",
    )

    def get(self, character_id: str) -> Character | None:
        """Return the character with this id, or ``None``."""
        return next((c for c in self.characters if c.id == character_id), None)

    def replace(self, character: Character) -> "Cast":
        """Return a copy with ``character`` swapped in, or appended if it is new."""
        if self.get(character.id) is None:
            return self.model_copy(update={"characters": (*self.characters, character)})
        updated = tuple(character if c.id == character.id else c for c in self.characters)
        return self.model_copy(update={"characters": updated})
