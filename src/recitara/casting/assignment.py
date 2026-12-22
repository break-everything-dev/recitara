"""Hands out an engine's voices, the most important characters first."""

import zlib
from collections.abc import Collection

from recitara.casting.blending import blend_of, mix
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID, Cast, Character, CharacterRole
from recitara.domain.voice import EngineVoice
from recitara.ports import SpeechEngine

_RANKS = (
    CharacterRole.NARRATOR,
    CharacterRole.MAIN,
    CharacterRole.SUPPORTING,
    CharacterRole.MINOR,
    CharacterRole.GROUP,
)
_IDENTITY = 0.4
"""How much of a character's usual voice stays in the voice of another phase of life. Enough
to recognise the family, not enough to make the child sound forty."""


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

    The same cast, engine and seed give the same voices. Forcing a new voice on selected
    characters (``only``) also steers away from the voice they had, because somebody who
    asks for another voice does not want the same one again.

    Characters without a line are cast last and stand in nobody's way. They do get a voice,
    because the user may still give them a line.
    """
    engine_id = engine.info.id
    start_afresh = force and only is None
    chosen = [
        character
        for character in cast.characters
        if (only is None or character.id in only) and needs_voice(cast, character)
    ]
    taken = [
        voice
        for character in cast.characters
        if (character.voice_locked or character not in chosen or not start_afresh)
        and not _is_silent(cast, character)
        for voice in _voices_of(character, engine_id)
    ]
    for character in sorted(chosen, key=lambda c: _importance(cast, c)):
        replace = force and not character.voice_locked
        own = _voices_of(character, engine_id)
        others = [voice for voice in taken if voice not in own]
        finished = _with_voices(
            character,
            engine,
            others=others,
            unwanted=own if replace and not start_afresh else [],
            # One seed per person: whatever an engine leaves to chance stays the same for
            # life, and adding a character does not reshuffle everybody else.
            seed=zlib.crc32(f"{seed}:{character.id}".encode()),
            replace=replace,
        )
        taken = others + _voices_of(finished, engine_id)
        cast = cast.replace(finished)
    return cast


def needs_voice(cast: Cast, character: Character) -> bool:
    """Whether a character has to be cast.

    A first-person narrator borrows a voice, and an unknown speaker the narrator's.
    """
    if character.id == NARRATOR_ID:
        return cast.narrator_is is None or cast.get(cast.narrator_is) is None
    return character.id != UNKNOWN_ID


def _importance(cast: Cast, character: Character) -> tuple[int, int]:
    tells_the_story = character.id == NARRATOR_ID or character.id == cast.narrator_is
    rank = 0 if tells_the_story else _RANKS.index(character.role)
    if _is_silent(cast, character):
        rank = len(_RANKS)
    return rank, -character.line_count  # sorted() is stable: the cast's order breaks ties.


def _is_silent(cast: Cast, character: Character) -> bool:
    """Whether a character never speaks. If nobody seems to, lines were not counted yet."""
    if character.line_count or character.id in (NARRATOR_ID, cast.narrator_is):
        return False
    return any(other.line_count for other in cast.characters if other.id != NARRATOR_ID)


def _voices_of(character: Character, engine_id: str) -> list[EngineVoice]:
    wardrobes = (character.voices, *(phase.voices for phase in character.phases))
    return [voices[engine_id] for voices in wardrobes if engine_id in voices]


def _with_voices(
    character: Character,
    engine: SpeechEngine,
    *,
    others: list[EngineVoice],
    unwanted: list[EngineVoice],
    seed: int,
    replace: bool,
) -> Character:
    """Return ``character`` with a voice for ordinary times and one for each phase."""
    engine_id = engine.info.id
    usual = None if replace else character.voices.get(engine_id)
    if usual is None:
        usual = engine.cast_voice(character.design, taken=(*others, *unwanted), seed=seed)
    phases = []
    for phase in character.phases:
        voice = None if replace else phase.voices.get(engine_id)
        if voice is None:
            # Not told to avoid the usual voice: it is the same person after all.
            voice = _recognisable(
                usual, engine.cast_voice(phase.design, taken=tuple(others), seed=seed)
            )
        phases.append(phase.model_copy(update={"voices": {**phase.voices, engine_id: voice}}))
    return character.model_copy(
        update={"voices": {**character.voices, engine_id: usual}, "phases": tuple(phases)}
    )


def _recognisable(usual: EngineVoice, phase: EngineVoice) -> EngineVoice:
    """Return the phase's voice with some of the usual one mixed in, where that is possible."""
    one, other = blend_of(usual), blend_of(phase)
    if not one or not other or one == other:
        return phase
    return phase.model_copy(
        update={"params": {**phase.params, "blend": mix(other, one, _IDENTITY)}}
    )
