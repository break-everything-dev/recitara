"""Engines with a phoneme stage can say beforehand how they will read a word."""

import shutil

import pytest

from recitara.tts.foretelling import from_espeak, from_flite
from recitara.tts.registry import get_engine, list_engines

WORDS = ("Caoimhe", "Kvasir", "Hartley")


def test_what_espeak_prints_becomes_our_own_script() -> None:
    printed = {"Caoimhe": "kˈiːvə", "Hartley": "(en-us)hˈɑːɹ_tli(en-gb)", "Odd": "⟨?⟩"}
    assert from_espeak(printed) == {"Caoimhe": "ˈkiːvə", "Hartley": "ˈhɑːrtli"}


def test_what_flite_prints_is_taken_apart_at_the_pauses() -> None:
    printed = "pau hh aa r t l iy pau \npau k iy v ax pau \n"
    assert from_flite(["Hartley", "Caoimhe"], printed) == {
        "Hartley": "ˈhɑːrtliː",
        "Caoimhe": "ˈkiːvə",
    }
    assert from_flite(["one", "two", "three"], printed) == {}, "nobody can tell which is which"


@pytest.mark.parametrize("engine_id", ["espeak", "flite"])
def test_the_programs_are_asked_word_by_word(engine_id: str) -> None:
    if shutil.which({"espeak": "espeak-ng"}.get(engine_id, engine_id)) is None:
        pytest.skip(f"{engine_id} is not installed")
    said = get_engine(engine_id).foretell(WORDS)
    assert set(said) == set(WORDS)
    assert said["Hartley"].startswith("ˈhɑːrtli")


def test_engines_that_cannot_tell_say_nothing() -> None:
    silent = {"pico", "pocket", "chatterbox", "gemini", "openai", "elevenlabs", "system"}
    for info in list_engines():
        if info.id in silent:
            assert get_engine(info.id).foretell(WORDS) == {}
