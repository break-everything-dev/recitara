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

ROWS = 510


class FakeKokoro:
    """Each voice is a constant table, so a blend can be read off the result."""

    styles = {  # noqa: RUF012
        "af_heart": np.linspace(1, 2, ROWS)[:, None, None] * np.ones((1, 1, 4)),
        "bm_george": np.linspace(3, 4, ROWS)[:, None, None] * np.ones((1, 1, 4)),
        "bm_lewis": np.linspace(5, 6, ROWS)[:, None, None] * np.ones((1, 1, 4)),
    }

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def get_voices(self) -> list[str]:
        return list(self.styles)

    def get_voice_style(self, name: str) -> Any:
        return self.styles[name]

    def create(self, text: str, **options: Any) -> tuple[Any, int]:
        self.calls.append({"text": text, **options})
        return 0.3 * np.sin(np.arange(12000) / 20, dtype=np.float32), 24000


@pytest.fixture
def model() -> FakeKokoro:
    return FakeKokoro()


@pytest.fixture
def engine(model: FakeKokoro) -> KokoroEngine:
    engine = KokoroEngine()
    engine._model = model
    return engine


def say(engine: KokoroEngine, params: dict[str, Any], **request: Any) -> None:
    voice = EngineVoice(engine="kokoro", params=params)
    engine.synthesise(SpeechRequest(text="Good evening to you all.", voice=voice, **request))


def test_shares_are_relative_and_the_larger_one_sets_the_dialect(
    engine: KokoroEngine, model: FakeKokoro
) -> None:
    say(engine, {"blend": {"bm_george": 3, "af_heart": 1}})
    say(engine, {"blend": {"bm_george": 0.1, "af_heart": 0.3}})
    british, american = model.calls
    assert british["voice"][-1, 0, 0] == pytest.approx(0.75 * 4 + 0.25 * 2)
    assert (british["lang"], american["lang"]) == ("en-gb", "en-us")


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
    for text in ("Stop!", "Stop at once, I say!"):
        engine.synthesise(SpeechRequest(text=text, voice=voice))
    assert [call["speed"] for call in model.calls] == [1.0, 0.8]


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
