"""How each engine is told the sound of a word it cannot know."""

import base64
import json
import shutil
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import respx
from pydantic import JsonValue

from recitara.domain.voice import EngineVoice
from recitara.ports import SaidAs, SpeechRequest
from recitara.tts.base import Engine
from recitara.tts.clips import to_clip
from recitara.tts.credentials import set_credentials
from recitara.tts.elevenlabs import ElevenLabsEngine
from recitara.tts.espeak import EspeakEngine
from recitara.tts.flite import FliteEngine
from recitara.tts.gemini import GeminiEngine
from recitara.tts.kokoro import KokoroEngine
from recitara.tts.kokoro_model import phonemes_around
from recitara.tts.marked import MarkedText, fenced, without_hyphens_at_fences
from recitara.tts.openai import OpenAIEngine
from recitara.tts.openai_compatible import OpenAICompatibleEngine
from recitara.tts.pico import PicoEngine
from recitara.tts.piper import PiperEngine
from recitara.tts.registry import get_engine, list_engines

LINE = "Then Siobhán’s [[dog]] barked."
SAID = SaidAs(5, 14, "ʃɪˈvɔːnz", "shih-vawnz")
PICO_LINE = "Then " + fenced("SIv'O:nz") + " [[dog]] barked."
ONLY_RESPELT = SaidAs(5, 14, "", "shih-vawnz")


class Remembering:
    """Stands in for ``_speak`` and keeps what the engine would have said."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, engine: Engine) -> None:
        self.lines: list[str] = []

        def speak(text: str, request: SpeechRequest) -> Any:
            self.lines.append(text)
            return to_clip([0.5, -0.5] * 4000, 8000)

        monkeypatch.setattr(engine, "_speak", speak)


def line_for(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, said: SaidAs = SAID, **params: JsonValue
) -> str:
    heard = Remembering(monkeypatch, engine)
    voice = EngineVoice(engine=engine.info.id, params=params)
    engine.synthesise(SpeechRequest(text=LINE, voice=voice, sounds=(said,)))
    return " ".join(heard.lines)


@pytest.mark.parametrize(
    ("engine", "params", "line"),
    [
        (EspeakEngine(), {"voice": "en"}, "Then [[SIv'O:nz]] [ [dog]] barked."),
        (PiperEngine(), {"voice": "en_GB-vctk-medium"}, "Then [[ ʃɪvˈɔːnz ]] [ [dog]] barked."),
        (FliteEngine(), {}, f"Then {fenced('sh ih0 v ao1 n z')} [[dog]] barked."),
        (
            PicoEngine(),
            {"voice": "en-GB"},
            PICO_LINE,
        ),
        (KokoroEngine(), {"blend": {"bf_alice": 1}}, f"Then {fenced('ʃɪvˈɔːnz')} [[dog]] barked."),
        (ElevenLabsEngine(), {"model": "eleven_v4"}, "Then /ʃɪˈvɔːnz/ [[dog]] barked."),
        (
            ElevenLabsEngine(),
            {"model": "eleven_multilingual_v2"},
            "Then Shih-vawnz [[dog]] barked.",
        ),
        (OpenAICompatibleEngine(), {}, "Then Shih-vawnz [[dog]] barked."),
        (OpenAIEngine(), {}, LINE),
        (GeminiEngine(), {}, LINE),
    ],
    ids=lambda value: value.info.id if isinstance(value, Engine) else "",
)
def test_every_engine_writes_the_sound_its_own_way(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, params: dict[str, JsonValue], line: str
) -> None:
    assert line_for(monkeypatch, engine, **params) == line


@pytest.mark.parametrize("engine", [EspeakEngine(), KokoroEngine(), GeminiEngine()])
def test_without_phonemes_a_word_is_respelt_everywhere(
    monkeypatch: pytest.MonkeyPatch, engine: Engine
) -> None:
    line = line_for(monkeypatch, engine, ONLY_RESPELT, voice="en", blend={"bf_alice": 1})
    assert line.startswith("Then Shih-vawnz ")


def test_the_engines_that_say_so_take_phonemes() -> None:
    engines = {info.id: info.capabilities for info in list_engines()}
    able = {engine_id for engine_id, able_to in engines.items() if able_to.phonemes}
    # Pico is not on every system.
    assert able == engines.keys() & (
        {"espeak", "piper", "piper-libritts", "flite", "pico", "kokoro", "elevenlabs"}
    )
    for engine_id in able:
        assert type(get_engine(engine_id))._phonemes is not Engine._phonemes


def test_marks_survive_the_division_of_a_long_line() -> None:
    text = "One two three. Then Siobhán spoke."
    marked = MarkedText(text, (SaidAs(20, 27, "ʃɪˈvɔːn"),))
    first, second = marked.split(20)
    assert (first.sounds, second.text) == ((), "Then Siobhán spoke.")
    assert second.written(lambda said: f"<{said.ipa}>") == "Then <ʃɪˈvɔːn> spoke."


# --- Kokoro ----------------------------------------------------------------------------------


def test_the_words_around_a_given_sound_are_said_as_they_would_be_anyway() -> None:
    """'the' differs before a vowel, so something has to stand in the word's place."""

    def letters(text: str) -> str:
        said = {"Zobvo": "zˈɒbvəʊ", "Obvozo": "ɒbvˈəʊzəʊ", "saw": "sˈɔː"}
        words = text.split()
        for at, word in enumerate(words):
            if word == "the":
                vowel = words[at + 1 : at + 2] == ["Obvozo"]
                words[at] = "ðɪ" if vowel else "ðə"
        return " ".join(said.get(word, word) for word in words)

    text = f"the {fenced('ˈiːlɔɪ')} saw the {fenced('mˈɔːlɒk')}"
    assert phonemes_around(text, letters) == "ðɪ ˈiːlɔɪ sˈɔː ðə mˈɔːlɒk"


def test_a_sound_is_never_lost_even_if_its_stand_in_is() -> None:
    text = f"the {fenced('mˈɔːlɒk')} came"
    assert "mˈɔːlɒk" in phonemes_around(text, lambda some: some.replace("Zobvo", "?"))


# --- Real programs ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("engine", "program"),
    [(EspeakEngine(), "espeak-ng"), (FliteEngine(), "flite"), (PicoEngine(), "pico2wave")],
    ids=["espeak", "flite", "pico"],
)
def test_installed_programs_make_a_sound_of_it(engine: Engine, program: str) -> None:
    if shutil.which(program) is None:
        pytest.skip(f"needs {program}")
    voice = engine.cast_voice(_design())
    text = "Say Shh & go <home>, now."
    told = SaidAs(4, 7, "ʃʃʃ")
    alone = engine.synthesise(SpeechRequest(text=text, voice=voice))
    with_sound = engine.synthesise(SpeechRequest(text=text, voice=voice, sounds=(told,)))
    # Three letters take a second to name; a hiss does not.
    assert with_sound.duration_s != alone.duration_s
    assert with_sound.duration_s > 0.8


def _design() -> Any:
    from recitara.domain.voice import VoiceDesign

    return VoiceDesign()


# --- Services that take directions ------------------------------------------------------------


@pytest.fixture
def _keys() -> Iterator[None]:
    for name in ("openai", "gemini"):
        set_credentials(name, {"api_key": "secret"})
    yield
    for name in ("openai", "gemini"):
        set_credentials(name, {})


@pytest.mark.usefixtures("_keys")
def test_a_directed_voice_is_told_beside_the_text() -> None:
    engine = OpenAIEngine()
    voice = EngineVoice(engine="openai", params={"voice": engine.voices()[0].id})
    sound = base64.b64encode(_wav()).decode()
    answer = {"choices": [{"message": {"audio": {"data": sound, "transcript": LINE}}}]}
    with respx.mock as server:
        route = server.post(url__startswith="https://api.openai.com").mock(
            return_value=httpx.Response(200, json=answer)
        )
        engine.synthesise(SpeechRequest(text=LINE, voice=voice, sounds=(SAID,)))
    system, user = json.loads(route.calls.last.request.content)["messages"]
    assert "Pronounce “Siobhán’s” as shih-VAWNZ (/ʃɪˈvɔːnz/)." in system["content"]
    assert LINE in user["content"]


def _wav() -> bytes:
    import io

    import numpy as np
    import soundfile

    buffer = io.BytesIO()
    soundfile.write(buffer, 0.4 * np.sin(np.arange(12000) / 10), 24000, format="WAV")
    return buffer.getvalue()


def test_no_hyphen_is_left_next_to_markup() -> None:
    """Pico would say "hyphen": "nuh-nuh, hyphen, no"."""
    text = f"{fenced('n@n@')}-no, an un-{fenced('SIv')}-like well-known man"
    assert without_hyphens_at_fences(text) == (
        f"{fenced('n@n@')} no, an un {fenced('SIv')} like well-known man"
    )
