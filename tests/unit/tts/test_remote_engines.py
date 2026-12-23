"""Remote engines against a mock server: what we send, and what we make of the answers."""

import base64
import io
import json
from collections.abc import Iterator
from typing import Any

import httpx
import numpy as np
import pytest
import respx
import soundfile as sf
from voice_designs import Designer

from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.voice import EngineVoice, Gender
from recitara.ports import EngineUnavailableError, SpeechEngine, SpeechRequest
from recitara.surroundings import lending
from recitara.tts import web
from recitara.tts.clips import SpeechError
from recitara.tts.credentials import credential, set_credentials
from recitara.tts.elevenlabs import ElevenLabsEngine
from recitara.tts.gemini import GeminiEngine
from recitara.tts.openai import OpenAIEngine
from recitara.tts.openai_compatible import OpenAICompatibleEngine

LINE = "Who goes there?"
SECRET = "sk-very-secret"
SOBBING = Delivery(
    emotion=Emotion.SAD, loudness=Loudness.WHISPER, vocalisations=(Vocalisation.SOBBING,)
)


@pytest.fixture(autouse=True)
def _keys(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(web, "_FIRST_WAIT_S", 0.0)
    names = ("openai", "elevenlabs", "gemini", "openai-compatible")
    for name in names:
        set_credentials(name, {"api_key": SECRET, "base_url": "http://box:8880/v1/"})
    yield
    for name in names:
        set_credentials(name, {})


@pytest.fixture
def server() -> Iterator[respx.MockRouter]:
    with respx.mock as router:
        yield router


def wav() -> bytes:
    samples = 0.4 * np.sin(np.arange(12000) / 10)
    buffer = io.BytesIO()
    sf.write(buffer, samples, 24000, format="WAV")
    return buffer.getvalue()


def sent(route: respx.Route) -> Any:
    return json.loads(route.calls.last.request.content)


def say(
    engine: SpeechEngine, voice: dict[str, Any], delivery: Delivery | None = None, text: str = LINE
) -> float:
    chosen = EngineVoice(engine=engine.info.id, params=voice)
    request = SpeechRequest(text=text, voice=chosen, delivery=delivery or Delivery())
    return engine.synthesise(request).duration_s


# --- ElevenLabs ------------------------------------------------------------------------


def speech_route(server: respx.MockRouter) -> respx.Route:
    route = server.post(url__startswith="https://api.elevenlabs.io/v1/text-to-speech/v1")
    return route.respond(content=wav())


def test_elevenlabs_directs_acting_models_with_tags(server: respx.MockRouter) -> None:
    route = speech_route(server)
    say(ElevenLabsEngine(), {"voice": "v1", "model": "eleven_v4"}, SOBBING)
    assert sent(route)["text"] == f"[whispers] [sad] [crying] {LINE}"


def test_elevenlabs_never_sends_tags_to_a_model_that_would_read_them(
    server: respx.MockRouter,
) -> None:
    route = speech_route(server)
    say(ElevenLabsEngine(), {"voice": "v1", "model": "eleven_multilingual_v2"}, SOBBING)
    assert sent(route)["text"] == LINE


def test_elevenlabs_casts_from_the_account_by_label(
    server: respx.MockRouter, design: Designer
) -> None:
    def entry(name: str, **labels: str) -> dict[str, Any]:
        return {"voice_id": name, "name": name, "category": "premade", "labels": labels}

    first = {
        "voices": [entry("Ann", gender="female", age="young", accent="american"), entry("Odd")],
        "has_more": True,
        "next_page_token": "p2",
    }
    second = {"voices": [entry("Hugh", gender="Male", age="old", accent="british")]}
    route = server.get("https://api.elevenlabs.io/v2/voices")
    route.side_effect = [httpx.Response(200, json=first), httpx.Response(200, json=second)]
    engine = ElevenLabsEngine()
    engine.close()

    voice = engine.cast_voice(design(Gender.MALE, age=72, accent="en-GB"))

    assert voice.params["voice"] == "Hugh"
    assert route.calls.last.request.url.params["next_page_token"] == "p2"


def test_elevenlabs_does_not_let_a_voice_id_choose_the_address(server: respx.MockRouter) -> None:
    route = server.post(url__startswith="https://api.elevenlabs.io/v1/text-to-speech/")
    route.respond(content=wav())
    say(ElevenLabsEngine(), {"voice": "../voices/add?", "model": "eleven_v4"})
    assert route.calls.last.request.url.raw_path.startswith(b"/v1/text-to-speech/..%2Fvoices%2F")


# --- Gemini ----------------------------------------------------------------------------


def test_gemini_keeps_direction_out_of_the_text(server: respx.MockRouter) -> None:
    audio = {"type": "audio", "data": base64.b64encode(wav()).decode()}
    answer = {"steps": [{"type": "model_output", "content": [audio]}]}
    route = server.post(url__regex=r".*/interactions").respond(json=answer)
    say(GeminiEngine(), {"voice": "Kore", "instructions": "An old queen."}, SOBBING)
    [content] = sent(route)["input"][0]["content"]
    assert content["text"] == f"<sob> {LINE}"
    assert content["annotations"][0]["style"] == "An old queen. Sad, in a whisper, sobbing."


def test_gemini_does_not_take_angle_brackets_in_the_book_for_directions(
    server: respx.MockRouter,
) -> None:
    audio = {"type": "audio", "data": base64.b64encode(wav()).decode()}
    route = server.post(url__regex=r".*/interactions").respond(
        json={"steps": [{"type": "model_output", "content": [audio]}]}
    )
    say(GeminiEngine(), {"voice": "Kore"}, text="He wrote <laugh> on the wall.")
    assert "<" not in sent(route)["input"][0]["content"][0]["text"]


# --- OpenAI ----------------------------------------------------------------------------


def chat_answer(transcript: str) -> httpx.Response:
    audio = {"data": base64.b64encode(wav()).decode(), "transcript": transcript}
    return httpx.Response(200, json={"choices": [{"message": {"audio": audio}}]})


def test_openai_discards_a_take_that_answers_instead_of_reading(server: respx.MockRouter) -> None:
    route = server.post("https://api.openai.com/v1/chat/completions")
    route.side_effect = [chat_answer("It's just me, a friend!"), chat_answer("Who goes there")]
    assert say(OpenAIEngine(), {"voice": "cedar"}) > 0.3
    assert route.call_count == 2


def test_openai_gives_up_rather_than_deliver_other_words(server: respx.MockRouter) -> None:
    server.post("https://api.openai.com/v1/chat/completions").mock(chat_answer("How can I help?"))
    with pytest.raises(SpeechError, match="did not read the text as written"):
        say(OpenAIEngine(), {"voice": "cedar"})


NEVER = "I tell you once and for all that I will not marry him, whatever my father may say of it."


@pytest.mark.parametrize("lost", ["not ", "whatever ", "all "])
def test_openai_refuses_a_take_that_lost_a_single_word(server: respx.MockRouter, lost: str) -> None:
    route = server.post("https://api.openai.com/v1/chat/completions")
    route.mock(chat_answer(NEVER.replace(lost, "", 1)))
    with pytest.raises(SpeechError, match="did not read the text as written"):
        say(OpenAIEngine(), {"voice": "cedar"}, text=NEVER)


def test_openai_accepts_another_spelling_of_the_same_words(server: respx.MockRouter) -> None:
    route = server.post("https://api.openai.com/v1/chat/completions")
    route.mock(chat_answer("Everyone's gray today; tomorrow, 2 colors."))
    say(OpenAIEngine(), {"voice": "cedar"}, text="Every one’s grey to-day; to-morrow, two colours.")
    assert route.call_count == 1


# --- OpenAI-compatible servers ---------------------------------------------------------


def test_a_compatible_server_gets_the_speed_of_voice_and_line_combined(
    server: respx.MockRouter,
) -> None:
    route = server.post("http://box:8880/v1/audio/speech").respond(content=wav())
    say(OpenAICompatibleEngine(), {"voice": "af_heart", "speed": 0.8}, Delivery(pace=1.25))
    assert sent(route)["speed"] == pytest.approx(1.0)
    assert sent(route)["voice"] == "af_heart"


@pytest.mark.parametrize(
    "answer",
    [
        {"voices": ["bm_george", "custom"]},
        {"voices": [{"id": "bm_george"}, {"name": "custom"}]},
        ["bm_george", "custom"],
    ],
)
def test_reads_the_voice_list_in_every_shape_servers_send_it(
    server: respx.MockRouter, answer: Any
) -> None:
    server.get("http://box:8880/v1/audio/voices").respond(json=answer)
    engine = OpenAICompatibleEngine()
    engine.close()
    george, custom = engine.voices()
    assert george.gender is Gender.MALE  # known from our own measurements of Kokoro
    assert (custom.id, custom.gender) == ("custom", Gender.NEUTRAL)


def test_a_voice_remembers_its_model_and_server(server: respx.MockRouter, design: Designer) -> None:
    server.get(url__regex=r".*/audio/voices").respond(json=["bm_george"])
    route = server.post("http://box:8880/v1/audio/speech").respond(content=wav())
    engine = OpenAICompatibleEngine()
    engine.close()
    settings = {"base_url": "http://box:8880/v1", "model": "kokoro"}
    set_credentials("openai-compatible", settings)
    voice = engine.cast_voice(design(Gender.MALE))

    set_credentials("openai-compatible", {**settings, "model": "orpheus"})
    assert engine.cast_voice(design(Gender.MALE)) != voice
    say(engine, dict(voice.params))
    assert sent(route)["model"] == "kokoro"

    set_credentials("openai-compatible", {"base_url": "http://other/v1"})
    with pytest.raises(EngineUnavailableError, match="cast the character again"):
        say(engine, dict(voice.params))


@pytest.mark.parametrize("engine", [OpenAIEngine(), GeminiEngine()], ids=["openai", "gemini"])
def test_every_remote_voice_names_its_model(engine: SpeechEngine, design: Designer) -> None:
    assert engine.cast_voice(design()).params["model"]


def test_a_server_without_a_voice_list_can_still_speak(server: respx.MockRouter) -> None:
    server.get("http://box:8880/v1/audio/voices").respond(404)
    engine = OpenAICompatibleEngine()
    engine.close()
    assert [card.id for card in engine.voices()] == ["alloy"]


# --- Trouble, the same for all ---------------------------------------------------------


def test_waits_for_a_busy_server(server: respx.MockRouter) -> None:
    route = server.post("http://box:8880/v1/audio/speech")
    route.side_effect = [
        httpx.Response(429, headers={"retry-after": "0"}),
        httpx.ConnectError("refused"),
        httpx.Response(503),
        httpx.Response(200, content=wav()),
    ]
    assert say(OpenAICompatibleEngine(), {"voice": "a"}) > 0.3
    assert route.call_count == 4


def test_a_rejected_key_is_reported_at_once_and_never_quoted(server: respx.MockRouter) -> None:
    route = server.post("http://box:8880/v1/audio/speech")
    route.respond(401, json={"error": {"message": "invalid key"}})
    with pytest.raises(EngineUnavailableError, match="did not accept the key") as caught:
        say(OpenAICompatibleEngine(), {"voice": "a"})
    assert route.call_count == 1
    assert SECRET not in str(caught.value)


@pytest.mark.parametrize("engine", [OpenAIEngine, ElevenLabsEngine, GeminiEngine])
def test_without_a_key_the_status_says_where_to_get_one(
    engine: type[SpeechEngine], monkeypatch: pytest.MonkeyPatch
) -> None:
    for variable in ("OPENAI_API_KEY", "ELEVENLABS_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    set_credentials(engine.info.id, {})
    status = engine().status()
    assert not status.available
    assert "https://" in status.fix


def test_a_key_in_the_environment_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    set_credentials("openai", {})
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    assert OpenAIEngine().status().available


def test_our_own_variable_beats_the_stored_key_and_that_beats_a_general_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "general")
    assert credential("openai", "api_key", "OPENAI_API_KEY") == SECRET
    monkeypatch.setenv("RECITARA_OPENAI_API_KEY", "ours")
    assert credential("openai", "api_key", "OPENAI_API_KEY") == "ours"
    with lending({"RECITARA_OPENAI_API_KEY": "of the one who asks"}):
        assert credential("openai", "api_key", "OPENAI_API_KEY") == "of the one who asks"


@pytest.mark.parametrize("padding", [0, 290])
def test_a_key_that_a_service_repeats_is_not_passed_on(
    server: respx.MockRouter, padding: int
) -> None:
    told = f"{'x' * padding} Incorrect key: {SECRET}"
    server.post("https://api.test/speech").respond(401, json={"error": {"message": told}})
    with pytest.raises(EngineUnavailableError) as caught:
        web.send(
            "X", "POST", "https://api.test/speech", headers={"Authorization": f"Bearer {SECRET}"}
        )
    assert "sk-" not in str(caught.value)
