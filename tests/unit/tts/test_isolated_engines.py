"""Engines that run in a worker, without the models: what they ask for and what they keep."""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from voice_designs import Designer

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.voice import EngineVoice, Gender
from recitara.ports import CancelledByUserError, EngineUnavailableError, SpeechRequest
from recitara.tts.chatterbox import tags_for
from recitara.tts.clips import SpeechError
from recitara.tts.pocket import PocketEngine
from recitara.tts.qwen3 import Qwen3Engine


@pytest.fixture(autouse=True)
def _home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))


class Studio(Qwen3Engine):
    """Qwen3 with a stand-in for the process, noting every request."""

    def __init__(self) -> None:
        super().__init__()
        self.requests: list[tuple[str, dict[str, Any]]] = []

    def _ask(self, method: str, params: Mapping[str, Any]) -> AudioClip:
        self.requests.append((method, dict(params)))
        return AudioClip(np.sin(np.arange(24000) / 20, dtype=np.float32) * 0.3, 24000)


def test_a_designed_voice_is_recorded_once_and_reused(design: Designer) -> None:
    studio = Studio()
    sailor = design(Gender.MALE, age=68, description="A weary old sailor.")
    first, again = (studio.cast_voice(sailor, seed=3) for _ in range(2))
    assert first == again
    assert [method for method, _ in studio.requests] == ["design"]
    assert "A weary old sailor." in studio.requests[0][1]["description"]
    assert Path(str(first.params["reference_audio"])).is_file()


def test_two_characters_with_one_description_are_two_people(design: Designer) -> None:
    studio = Studio()
    guard = design(Gender.MALE, description="A bored guard.")
    first = studio.cast_voice(guard)
    second = studio.cast_voice(guard, taken=[first])
    assert first.params["reference_audio"] != second.params["reference_audio"]


def test_lines_are_spoken_from_the_recording_that_travelled_with_the_cast(tmp_path: Path) -> None:
    studio = Studio()
    recording = tmp_path / "imported.wav"
    recording.write_bytes(b"RIFF")
    params: dict[str, Any] = {"reference_audio": str(recording), "reference_text": "Hello."}
    voice = EngineVoice(engine="qwen3", params=params)
    studio.synthesise(SpeechRequest("Land ahead!", voice, language="en-GB", seed=4))
    [(method, sent)] = studio.requests
    assert method == "speak"
    assert sent == {**params, "text": "Land ahead!", "language": "English", "seed": 4}


def test_a_lost_recording_is_explained() -> None:
    voice = EngineVoice(engine="qwen3", params={"reference_audio": "/gone/qwen3-1.wav"})
    with pytest.raises(SpeechError, match="Cast the character again"):
        Studio().synthesise(SpeechRequest("Land ahead!", voice))


def test_closing_stops_a_long_text_between_two_pieces() -> None:
    class Closing(Studio):
        def _ask(self, method: str, params: Mapping[str, Any]) -> AudioClip:
            self.close()
            return super()._ask(method, params)

    studio, recording = Closing(), Path(os.environ["RECITARA_HOME"], "voice.wav")
    recording.write_bytes(b"RIFF")
    voice = EngineVoice(engine="qwen3", params={"reference_audio": str(recording)})
    with pytest.raises(CancelledByUserError):
        studio.synthesise(SpeechRequest("A long sentence, and another. " * 40, voice))
    assert len(studio.requests) == 1


def test_a_preset_that_is_not_ours_is_refused() -> None:
    voice = EngineVoice(engine="pocket", params={"voice": "/etc/passwd"})
    with pytest.raises(SpeechError, match="Cast the character again"):
        PocketEngine().synthesise(SpeechRequest("Hello.", voice))


def test_an_engine_that_is_not_installed_says_how_to_install_it() -> None:
    voice = EngineVoice(engine="pocket", params={"voice": "alba"})
    with pytest.raises(EngineUnavailableError, match="recitara engines install pocket"):
        PocketEngine().synthesise(SpeechRequest("Hello.", voice))


def test_chatterbox_only_gets_tags_it_was_trained_on() -> None:
    frightened = Delivery(
        emotion=Emotion.AFRAID, vocalisations=(Vocalisation.PANTING, Vocalisation.TREMBLING)
    )
    assert tags_for(frightened) == "[fear] [gasp]"
    whisper = Delivery(emotion=Emotion.ANGRY, loudness=Loudness.WHISPER)
    assert tags_for(whisper) == "[whispering]"
    sobbing = Delivery(emotion=Emotion.SAD, vocalisations=(Vocalisation.SOBBING,))
    assert tags_for(sobbing) == "[crying]"
    assert tags_for(Delivery()) == ""
