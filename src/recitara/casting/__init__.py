"""Turns character profiles into voices, and carries them from book to book."""

from collections.abc import Collection
from enum import StrEnum
from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.cast import Cast, Character
from recitara.domain.voice import EngineVoice
from recitara.ports import SpeechEngine


def design_voice(character: Character) -> Character:
    """Fill in every voice attribute the book left open, saying why.

    Attributes that are documented or set by the user are kept. The rest is inferred from
    age, gender, traits and role, with a reason a reviewer can disagree with.
    """
    raise NotImplementedError


def assign_voices(
    cast: Cast,
    engine: SpeechEngine,
    *,
    seed: int = 0,
    only: Collection[str] | None = None,
    force: bool = False,
) -> Cast:
    """Give every character, and every phase of a character, a voice on ``engine``.

    Existing voices are kept unless ``force``; locked voices are always kept. Important
    characters choose first, so they get the best and most distinct voices.
    """
    raise NotImplementedError


def voice_for(
    cast: Cast, character_id: str, engine_id: str, *, chapter: int, paragraph: int
) -> EngineVoice:
    """Return how a character sounds at one point in the book, phases and glides included.

    Unknown speakers fall back to the narrator. A first-person narrator uses the voice of
    the character telling the story.
    """
    raise NotImplementedError


class MergeAction(StrEnum):
    """What happened to a character when two casts met."""

    REUSED = "reused"
    NEW_VOICE = "new_voice"
    ADDED = "added"
    KEPT = "kept"


class MergeEntry(Model):
    """One line of the merge report."""

    character_id: str
    name: str
    action: MergeAction
    matched_with: str = ""
    note: str = ""


class MergeReport(Model):
    """What an import did, for the user to check."""

    entries: tuple[MergeEntry, ...] = ()


def export_cast(cast: Cast, target: Path) -> Path:
    """Write a portable ``*.cast.zip``: the dictionary plus any reference recordings."""
    raise NotImplementedError


def import_cast(source: Path, voices_dir: Path) -> Cast:
    """Read a ``*.cast.zip`` or bare ``cast.json``; recordings go into ``voices_dir``."""
    raise NotImplementedError


def merge_cast(current: Cast, imported: Cast) -> tuple[Cast, MergeReport]:
    """Bring the voices of an earlier book into this one.

    Characters are matched by id, name and alias. A match takes over the imported voice
    unless ``reuse_voice`` is off, in which case only the identity carries over.
    """
    raise NotImplementedError
