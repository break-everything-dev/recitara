"""Answers: how does this character sound at this point in the book?"""

from recitara.casting.blending import between
from recitara.domain.cast import NARRATOR_ID, Cast, Character, VoicePhase
from recitara.domain.voice import EngineVoice
from recitara.ports import RecitaraError

_HALF_A_CHAPTER = 40
"""Paragraphs after which a chapter counts as half read."""


class NotCastError(RecitaraError):
    """Nobody has been given a voice yet."""


def voice_for(
    cast: Cast, character_id: str, engine_id: str, *, chapter: int, paragraph: int
) -> EngineVoice:
    """Return how a character sounds at one point in the book, phases and glides included.

    Unknown speakers fall back to the narrator. A first-person narrator uses the voice of
    the character telling the story.
    """
    for character in _candidates(cast, character_id):
        voice = _voice_at(character, engine_id, chapter, paragraph)
        if voice is not None:
            return voice
    raise NotCastError(
        f"No voices have been chosen for the engine '{engine_id}' yet. Cast the voices first."
    )


def _candidates(cast: Cast, character_id: str) -> list[Character]:
    """Return whose voice to use, in order of preference."""
    teller = cast.get(cast.narrator_is) if cast.narrator_is else None
    narrators = [teller, cast.get(NARRATOR_ID)]
    speakers = narrators if character_id == NARRATOR_ID else [cast.get(character_id), *narrators]
    return [character for character in speakers if character is not None]


def _voice_at(
    character: Character, engine_id: str, chapter: int, paragraph: int
) -> EngineVoice | None:
    usual = character.voices.get(engine_id)
    phases = sorted(character.phases, key=lambda phase: (phase.chapter, phase.paragraph))
    begun = [phase for phase in phases if (phase.chapter, phase.paragraph) <= (chapter, paragraph)]
    current = begun[-1] if begun else None
    voice = current.voices.get(engine_id, usual) if current else usual
    if voice is None or len(begun) == len(phases):
        return voice
    coming = phases[len(begun)]
    target = coming.voices.get(engine_id, usual)
    if not coming.glide or target is None:
        return voice
    return between(voice, target, _share(current, coming, chapter, paragraph))


def _share(current: VoicePhase | None, coming: VoicePhase, chapter: int, paragraph: int) -> float:
    """Return how much of the way from one phase to the next has been covered.

    Within a chapter, paragraphs are counted. Across chapters their number is not known
    here, so each is assumed to be half over after 40 paragraphs and never quite finished:
    the voice still moves with every paragraph and never backwards.
    """
    start = (current.chapter, current.paragraph) if current else (0, 0)
    if start[0] == coming.chapter:
        share = (paragraph - start[1]) / (coming.paragraph - start[1])
    else:
        begin, end = _position(*start), _position(coming.chapter, coming.paragraph)
        share = (_position(chapter, paragraph) - begin) / (end - begin)
    # Steps of one per cent cannot be heard, and let neighbouring lines share cached clips.
    return round(share, 2)


def _position(chapter: int, paragraph: int) -> float:
    return chapter + paragraph / (paragraph + _HALF_A_CHAPTER)
