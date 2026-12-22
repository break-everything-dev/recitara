"""Kokoro's own logic, with a stand-in for the neural model."""

from typing import Any

import numpy as np
import pytest
from voice_designs import Designer

from recitara.domain.delivery import Delivery
from recitara.domain.voice import EngineVoice, Gender
from recitara.ports import SpeechRequest
from recitara.tts.clips import SpeechError
from recitara.tts.kokoro import KokoroEngine
from recitara.tts.kokoro_model import Spoken

ROWS = 510
LETTER = 2400
LINE = "Good evening to you all, and to whoever is standing behind the curtain."


class FakeKokoro:
    """Pronounces every letter as a tenth of a second of its own loudness, spaces as silence.

    The style of each voice is a constant, so a blend can be read off what is asked for.
    """

    names = tuple(voice.id for voice in KokoroEngine().voices())

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def voices(self) -> list[str]:
        return list(self.names)

    def style(self, voice: str) -> Any:
        return np.full((ROWS, 1, 256), self.number(voice), dtype=np.float32)

    def number(self, voice: str) -> float:
        return 1.0 + self.names.index(voice)

    def phonemes(self, text: str, dialect: str) -> str:
        self.dialect = dialect
        return " ".join(text.split())

    def split(self, phonemes: str) -> list[str]:
        return [phonemes]

    def fits(self, phonemes: str) -> bool:
        return len(phonemes) <= ROWS

    def speak(self, phonemes: str, style: Any, speed: float) -> Spoken:
        call = {"text": phonemes, "voice": style, "speed": speed, "lang": self.dialect}
        self.calls.append(call)
        levels = np.array([0.0 if c in " .,!" else ord(c) / 200 for c in phonemes])
        return Spoken(
            np.repeat(levels, LETTER).astype(np.float32), np.arange(len(phonemes) + 1) * LETTER
        )


@pytest.fixture
def model() -> FakeKokoro:
    return FakeKokoro()


@pytest.fixture
def engine(model: FakeKokoro) -> KokoroEngine:
    engine = KokoroEngine()
    engine._model = model  # type: ignore[assignment]
    return engine


def say(engine: KokoroEngine, params: dict[str, Any], **request: Any) -> None:
    voice = EngineVoice(engine="kokoro", params=params)
    engine.synthesise(SpeechRequest(text=LINE, voice=voice, **request))


def test_shares_are_relative_and_the_larger_one_sets_the_dialect(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    say(engine, {"blend": {"bm_george": 3, "af_heart": 1}})
    say(engine, {"blend": {"bm_george": 0.1, "af_heart": 0.3}})
    british, american = model.calls
    assert british["voice"][-1, 0, 0] == pytest.approx(
        0.75 * model.number("bm_george") + 0.25 * model.number("af_heart")
    )
    assert (british["lang"], american["lang"]) == ("en-gb", "en-us")


def test_sentences_differ_in_melody_but_not_in_voice(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    voice = EngineVoice(engine="kokoro", params={"blend": {"bf_emma": 1}})
    lines = [f"{number}: {LINE}" for number in range(12)]
    for text in (*lines, lines[0]):
        engine.synthesise(SpeechRequest(text=text, voice=voice, seed=7))
    styles = [call["voice"][0, 0] for call in model.calls]
    assert {float(style[0]) for style in styles} == {model.number("bf_emma")}
    assert len({float(style[200]) for style in styles}) > 3
    np.testing.assert_array_equal(styles[0], styles[-1])


def test_line_and_voice_pace_multiply_and_stay_within_what_the_model_can_do(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    blend = {"af_heart": 1}
    say(engine, {"blend": blend, "speed": 0.8}, delivery=Delivery(pace=1.2))
    say(engine, {"blend": blend, "speed": 1.6}, delivery=Delivery(pace=1.6))
    assert model.calls[0]["speed"] == pytest.approx(0.96)
    assert model.calls[1]["speed"] == 2.0


def test_a_single_word_is_never_drawn_out(engine: KokoroEngine, model: FakeKokoro) -> None:
    voice = EngineVoice(engine="kokoro", params={"blend": {"af_heart": 1}, "speed": 0.8})
    for text in ("Stop!", LINE):
        engine.synthesise(SpeechRequest(text=text, voice=voice))
    assert [call["speed"] for call in model.calls] == [1.0, 0.8]


def test_a_short_line_is_spoken_between_its_neighbours_and_only_it_is_kept(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    voice = EngineVoice(engine="kokoro", params={"blend": {"bf_emma": 1}, "speed": 0.9})
    clip = engine.synthesise(
        SpeechRequest(
            text="mmm nnn,",
            voice=voice,
            previous_text="The chapter before.\n\naaa bbb ccc",
            next_text="ddd eee fff",
        )
    )
    [call] = model.calls
    assert call["text"] == "aaa bbb ccc, mmm nnn, ddd eee fff."
    assert call["speed"] == 0.9
    heard = {round(float(level) * 200) for level in clip.samples[600:-600] if level > 0.4}
    assert heard == {ord("m"), ord("n")}
    assert clip.duration_s == pytest.approx(0.7, abs=0.2)


def test_the_neighbours_of_a_short_line_are_whole_words(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    voice = EngineVoice(engine="kokoro", params={"blend": {"bf_emma": 1}})
    around = "incomprehensible " * 20
    engine.synthesise(SpeechRequest("Stop!", voice, previous_text=around, next_text=around))
    [call] = model.calls
    words = call["text"].replace(",", "").replace(".", "").split()
    assert set(words) == {"incomprehensible", "Stop!"}
    assert len(words) < 10


def test_another_seed_gives_another_take_and_the_same_seed_the_same(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    for seed in (0, 1, 1, 2):
        say(engine, {"blend": {"af_heart": 1}}, seed=seed)
    speeds = [call["speed"] for call in model.calls]
    assert speeds[1] == speeds[2]
    assert len(set(speeds)) == 3
    assert all(abs(speed - 1) <= 0.02 for speed in speeds)


@pytest.mark.parametrize("blend", [None, {}, {"af_heart": 0}, {"af_heart": 2, "bm_lewis": -1}])
def test_a_blend_that_makes_no_sense_is_refused(engine: KokoroEngine, blend: Any) -> None:
    with pytest.raises(SpeechError, match="no usable blend"):
        say(engine, {"blend": blend})


def test_an_unknown_voice_is_named(engine: KokoroEngine) -> None:
    with pytest.raises(SpeechError, match="no voice called bm_ghost"):
        say(engine, {"blend": {"bm_ghost": 0.5, "bm_lewis": 0.5}})


def test_a_cast_of_forty_gets_forty_different_voices_of_the_right_gender(design: Designer) -> None:
    engine = KokoroEngine()
    taken: list[EngineVoice] = []
    for number in range(40):
        gender = Gender.MALE if number % 2 else Gender.FEMALE
        wanted = design(gender, age=20 + number, accent="en-GB" if number % 3 else "en-US")
        voice = engine.cast_voice(wanted, taken=taken)
        initials = {name[1] for name in voice.params["blend"]}  # type: ignore[union-attr]
        assert initials == {gender.value[0]}
        taken.append(voice)
    assert len({str(voice.params["blend"]) for voice in taken}) == 40


def test_blends_do_not_cross_accents(design: Designer) -> None:
    voice = KokoroEngine().cast_voice(design(Gender.MALE, accent="en-GB"))
    assert {name[0] for name in voice.params["blend"]} == {"b"}  # type: ignore[union-attr]
