"""How a character sounds at a given place in the book."""

import pytest

from recitara.casting import NotCastError, voice_for
from recitara.domain.cast import Cast, Character, VoicePhase
from recitara.domain.voice import EngineVoice, VoiceDesign, VoiceShaping


def voice(label: str, semitones: float = 0, **params: object) -> EngineVoice:
    return EngineVoice.model_validate(
        {
            "engine": "e",
            "label": label,
            "params": params,
            "shaping": VoiceShaping(pitch_semitones=semitones),
        }
    )


def phase(chapter: int, paragraph: int, sound: EngineVoice, *, glide: bool = False) -> VoicePhase:
    return VoicePhase(
        label=sound.label,
        chapter=chapter,
        paragraph=paragraph,
        design=VoiceDesign(),
        glide=glide,
        voices={"e": sound},
    )


def cast(*phases: VoicePhase, narrator_is: str | None = None) -> Cast:
    return Cast(
        characters=(
            Character(id="narrator", name="Narrator", voices={"e": voice("narrator")}),
            Character(id="jane", name="Jane", voices={"e": voice("jane")}, phases=phases),
            Character(id="mute", name="Mute"),
        ),
        narrator_is=narrator_is,
    )


def label(book: Cast, who: str, chapter: int = 0, paragraph: int = 0) -> str:
    return voice_for(book, who, "e", chapter=chapter, paragraph=paragraph).label


def test_a_phase_starts_at_its_paragraph_and_lasts_until_the_next() -> None:
    book = cast(phase(4, 2, voice("old")), phase(1, 5, voice("grown")))
    places = [(0, 0), (1, 4), (1, 5), (3, 99), (4, 1), (4, 2), (9, 0)]
    heard = [label(book, "jane", *place) for place in places]
    assert heard == ["jane", "jane", "grown", "grown", "grown", "old", "old"]


def test_a_glide_within_a_chapter_moves_evenly() -> None:
    book = cast(phase(0, 0, voice("a", -4)), phase(0, 20, voice("b", 4), glide=True))
    pitches = [
        voice_for(book, "jane", "e", chapter=0, paragraph=p).shaping.pitch_semitones
        for p in (0, 5, 10, 15, 20, 30)
    ]
    assert pitches == [-4, -2, 0, 2, 4, 4]


def test_a_glide_over_chapters_never_goes_back_and_arrives_on_time() -> None:
    book = cast(phase(1, 0, voice("a", 0)), phase(6, 10, voice("b", 10), glide=True))
    places = [(1, 0), (1, 30), (1, 200), (2, 0), (3, 40), (5, 90), (6, 9), (6, 10)]
    pitches = [
        voice_for(book, "jane", "e", chapter=c, paragraph=p).shaping.pitch_semitones
        for c, p in places
    ]
    assert pitches == sorted(pitches)
    assert pitches[0] == 0
    assert pitches[-1] == 10
    assert 4 < pitches[4] < 6


def test_blends_mix_and_everything_else_switches_half_way() -> None:
    young = voice("young", blend={"ann": 1.0}, speed=1.2, speaker=4)
    old = voice("old", blend={"ann": 0.2, "eve": 0.8}, speed=0.8, speaker=9)
    book = cast(phase(0, 0, young), phase(0, 100, old, glide=True))
    early = voice_for(book, "jane", "e", chapter=0, paragraph=25)
    late = voice_for(book, "jane", "e", chapter=0, paragraph=75)
    assert early.params == {"blend": {"ann": 0.8, "eve": 0.2}, "speed": 1.1, "speaker": 4}
    assert late.params == {"blend": {"ann": 0.4, "eve": 0.6}, "speed": 0.9, "speaker": 9}


def test_without_glide_the_voice_switches() -> None:
    book = cast(phase(0, 0, voice("a", -4)), phase(0, 20, voice("b", 4)))
    assert label(book, "jane", 0, 19) == "a"


def test_unknown_and_uncast_speakers_borrow_the_narrators_voice() -> None:
    assert label(cast(), "unknown") == "narrator"
    assert label(cast(), "mute") == "narrator"


def test_a_first_person_narrator_ages_with_the_teller() -> None:
    book = cast(phase(3, 0, voice("old jane")), narrator_is="jane")
    assert label(book, "narrator", 0) == "jane"
    assert label(book, "narrator", 3) == "old jane"
    assert label(book, "unknown", 3) == "old jane"


def test_an_uncast_engine_is_explained() -> None:
    with pytest.raises(NotCastError, match="Cast the voices first"):
        voice_for(cast(), "jane", "other", chapter=0, paragraph=0)
