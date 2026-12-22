"""Classic engines. Those that are installed really speak; they take milliseconds."""

import shutil
from itertools import pairwise
from pathlib import Path

import pytest
from voice_designs import Designer

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Loudness
from recitara.domain.voice import EngineVoice, Gender
from recitara.ports import SpeechEngine, SpeechRequest
from recitara.tts.clips import SpeechError
from recitara.tts.espeak import EspeakEngine
from recitara.tts.flite import FliteEngine
from recitara.tts.pico import PicoEngine
from recitara.tts.programs import run_program
from recitara.tts.system import parse_mac_voices

NEEDS_ESPEAK = pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="needs eSpeak NG")
AWKWARD = "-- “Fish & chips <at> [[five]]?” -5 degrees; $(whoami) 'quoted'."


def say(engine: SpeechEngine, voice: EngineVoice, text: str, **delivery: object) -> AudioClip:
    line = Delivery.model_validate(delivery)
    return engine.synthesise(SpeechRequest(text=text, voice=voice, delivery=line))


@pytest.mark.parametrize(
    ("engine", "program"),
    [(EspeakEngine(), "espeak-ng"), (FliteEngine(), "flite"), (PicoEngine(), "pico2wave")],
    ids=["espeak", "flite", "pico"],
)
def test_speaks_text_that_would_trip_a_shell_or_a_parser(
    engine: SpeechEngine, program: str, design: Designer
) -> None:
    if shutil.which(program) is None:
        pytest.skip(f"needs {program}")
    voice = engine.cast_voice(design())
    assert say(engine, voice, AWKWARD).duration_s > 2
    slow, fast = (say(engine, voice, "Good evening to you all.", pace=p) for p in (0.8, 1.3))
    assert slow.duration_s > 1.2 * fast.duration_s


@NEEDS_ESPEAK
def test_espeak_really_applies_the_variant(design: Designer) -> None:
    """With some language names, eSpeak 1.51 silently falls back to its default voice."""
    engine = EspeakEngine()
    for accent in ("en-GB", "en-US", "en-GB (Scottish)"):
        voice = engine.cast_voice(design(accent=accent))
        other = voice.model_copy(update={"params": {**voice.params, "variant": "m3"}})
        a, b = (say(engine, v, "Good evening.").samples for v in (voice, other))
        assert len(a) != len(b) or bool((a != b).any()), accent


def test_espeak_gives_every_character_a_voice_of_their_own(design: Designer) -> None:
    engine = EspeakEngine()
    taken: list[EngineVoice] = []
    for age in range(25, 65, 5):
        taken.append(engine.cast_voice(design(Gender.MALE, age=age), taken=taken))
    assert len({voice.params["variant"] for voice in taken}) == len(taken)


def test_espeak_reaches_the_pitch_itself(design: Designer) -> None:
    engine = EspeakEngine()
    voices = [engine.cast_voice(design(pitch=pitch)) for pitch in (-0.8, 0.0, 0.8)]
    assert all(voice.shaping.pitch_semitones == 0 for voice in voices)
    heights = [engine._heard(voice).pitch_hz or 0 for voice in voices]
    assert all(low < high for low, high in pairwise(heights))


@NEEDS_ESPEAK
def test_espeak_whispers(design: Designer) -> None:
    engine = EspeakEngine()
    voice = engine.cast_voice(design())
    spoken = say(engine, voice, "Somebody is on the stairs.")
    whispered = say(engine, voice, "Somebody is on the stairs.", loudness=Loudness.WHISPER)

    def repetition(clip: AudioClip) -> float:
        """How well the signal matches itself one period of the voice later."""
        middle = clip.samples[len(clip.samples) // 3 :][:6000]
        lags = range(clip.sample_rate // 300, clip.sample_rate // 100)
        energy = float(middle @ middle)
        return max(float(middle[:-lag] @ middle[lag:]) for lag in lags) / energy

    assert repetition(whispered) < 0.5 * repetition(spoken)


def test_a_failing_program_is_quoted() -> None:
    with pytest.raises(SpeechError, match=r"Toy failed: .*nowhere"):
        run_program("Toy", ["ls", str(Path("/nowhere"))])


def test_reads_the_voice_list_of_macos() -> None:
    listing = (
        "Daniel              en_GB    # Hello! My name is Daniel.\n"
        "Grandma (English (US)) en_US    # Hello! My name is Grandma.\n"
        "Samantha (Enhanced) en_US    # Hello! My name is Samantha.\n"
        "Thomas              fr_FR    # Bonjour !\n"
        "\n"
    )
    best, *_ = cards = parse_mac_voices(listing)
    assert best.id == "Samantha (Enhanced)"
    by_name = {card.id: card for card in cards}
    assert by_name["Daniel"].gender is Gender.MALE
    assert by_name["Daniel"].accent == "en-GB"
    assert by_name["Grandma (English (US))"].age == 70
