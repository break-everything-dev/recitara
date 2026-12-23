"""Real models: does a listener understand what was said, and is every word there?

    uv run pytest -m models tests/integration/tts

Engines that are not installed are skipped.
"""

import re
import sys
from collections.abc import Iterator
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.signal import resample_poly

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery
from recitara.domain.evidence import Attributed
from recitara.domain.voice import EngineVoice, Gender, VoiceDesign
from recitara.paths import models_dir
from recitara.ports import SpeechEngine, SpeechRequest
from recitara.tts.registry import get_engine

pytestmark = pytest.mark.models

SENTENCE = (
    "When Mr. Otis bought the old house, everyone told him that he was doing a very foolish "
    "thing, as there was no doubt at all that the place was haunted."
)
LONG = " ".join([SENTENCE, "He laughed, and paid the price that was asked."] * 3)


@pytest.fixture(scope="module", params=["kokoro", "piper", "pocket"])
def engine(request: pytest.FixtureRequest) -> Iterator[SpeechEngine]:
    engine = get_engine(request.param)
    if not engine.status().available:
        pytest.skip(f"{request.param} is not installed")
    yield engine
    engine.close()


@pytest.fixture(scope="module")
def ears() -> Any:
    whisper = pytest.importorskip("faster_whisper")
    return whisper.WhisperModel("base.en", compute_type="int8", download_root=str(models_dir()))


def person(gender: Gender, age: int) -> VoiceDesign:
    return VoiceDesign(gender=Attributed(value=gender), age=Attributed(value=age))


def understood(ears: Any, clip: AudioClip, text: str) -> float:
    audio = resample_poly(clip.samples, 16000, clip.sample_rate).astype(np.float32)
    segments, _ = ears.transcribe(audio, beam_size=1)
    heard = " ".join(segment.text for segment in segments)
    wanted, got = (re.findall(r"[a-z]+", words.lower()) for words in (text, heard))
    return SequenceMatcher(None, wanted, got, autojunk=False).ratio()


def test_a_cast_of_four_is_understood(engine: SpeechEngine, ears: Any) -> None:
    people = [(Gender.MALE, 45), (Gender.FEMALE, 30), (Gender.MALE, 70), (Gender.FEMALE, 16)]
    taken: list[EngineVoice] = []
    for gender, age in people:
        taken.append(engine.cast_voice(person(gender, age), taken=taken))
        clip = engine.synthesise(SpeechRequest(text=SENTENCE, voice=taken[-1]))
        assert understood(ears, clip, SENTENCE) > 0.9, taken[-1].label


@pytest.mark.parametrize("tag", ["she said,", "his father cried,", "said Virginia,"])
def test_a_tag_keeps_its_first_sound(engine: SpeechEngine, ears: Any, tag: str) -> None:
    voice = engine.cast_voice(person(Gender.MALE, 40))
    clip = engine.synthesise(
        SpeechRequest(
            text=tag, voice=voice, previous_text="Come here to me,", next_text="have you no place?"
        )
    )
    assert understood(ears, clip, tag) == 1


def test_text_beyond_the_limit_is_read_to_the_end(engine: SpeechEngine, ears: Any) -> None:
    assert len(LONG) > engine.info.capabilities.max_chars
    voice = engine.cast_voice(person(Gender.FEMALE, 30))
    clip = engine.synthesise(SpeechRequest(text=LONG, voice=voice))
    assert understood(ears, clip, LONG) > 0.93


def test_one_word_is_a_whole_word(engine: SpeechEngine) -> None:
    voice = engine.cast_voice(person(Gender.FEMALE, 30))
    clip = engine.synthesise(SpeechRequest(text="Never!", voice=voice))
    assert 0.4 < clip.duration_s < 1.6


def test_pace_changes_the_length(engine: SpeechEngine) -> None:
    if not engine.info.capabilities.pace:
        pytest.skip("this engine has one speed")
    voice = engine.cast_voice(person(Gender.MALE, 45))
    slow, fast = (
        engine.synthesise(SpeechRequest(SENTENCE, voice, Delivery(pace=pace))).duration_s
        for pace in (0.8, 1.25)
    )
    assert slow > 1.35 * fast


@pytest.mark.skipif(sys.platform != "linux", reason="reads /proc")
def test_closing_gives_the_memory_back(engine: SpeechEngine) -> None:
    def megabytes() -> int:
        status = Path("/proc/self/status").read_text(encoding="utf-8")
        return next(int(line.split()[1]) for line in status.splitlines() if "VmRSS" in line) // 1024

    request = SpeechRequest(SENTENCE, engine.cast_voice(person(Gender.MALE, 45)))
    engine.close()
    before = megabytes()
    engine.synthesise(request)
    engine.close()
    assert megabytes() < before + 60
    engine.synthesise(request)


def test_the_same_request_gives_the_same_audio_if_the_engine_says_so(engine: SpeechEngine) -> None:
    if not engine.info.capabilities.deterministic:
        pytest.skip("this engine never says anything twice the same way")
    request = SpeechRequest("Good evening.", engine.cast_voice(person(Gender.MALE, 45)), seed=5)
    np.testing.assert_array_equal(
        engine.synthesise(request).samples, engine.synthesise(request).samples
    )
