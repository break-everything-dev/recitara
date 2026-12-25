"""Nothing that is not an abbreviation is ever read letter by letter, whatever comes in."""

import random
import string

import pytest
from pronunciation_set import WORDS, names_letters

from recitara.ports import SaidAs
from recitara.pronunciation.notations import arpabet, espeak_input, espeak_ipa, xsampa
from recitara.pronunciation.sayable import is_sayable
from recitara.pronunciation.sounds import to_ipa
from recitara.pronunciation.spelling import is_odd
from recitara.pronunciation.suggesting import suggest

LETTERS = {"FBI", "BBC", "RSPCA", "DNA", "KGB", "LAPD", "HMS"}
NOISES = ["Shh", "Shhhh", "Pfft", "Brrr", "Hmm", "Hm", "Psst", "Tsk", "Grrr", "Zzz", "Mmm", "Sst"]


@pytest.mark.parametrize("word", [row["word"] for row in WORDS])
def test_every_word_of_the_test_set_gets_sounds_unless_its_letters_are_meant(word: str) -> None:
    said = suggest(word).phones
    if word in LETTERS:
        assert not said
    else:
        assert said
        assert not names_letters(word, said)


@pytest.mark.parametrize("seed", range(4))
def test_any_heap_of_letters_becomes_something_a_voice_can_say(seed: int) -> None:
    chance = random.Random(seed)
    for _ in range(60):
        letters = chance.choices(string.ascii_lowercase, k=chance.randint(1, 9))
        word = "".join(letters).capitalize()
        said = suggest(word).phones
        assert said, word
        assert is_sayable(said) or word.lower() in {"s", "sh"}, (word, to_ipa(said))
        assert not names_letters(word, said) or len(word) == 1, (word, to_ipa(said))


@pytest.mark.parametrize("noise", NOISES)
def test_noises_are_made_and_not_spelt(noise: str) -> None:
    said = suggest(noise)
    assert "noise" in said.reason
    assert not names_letters(noise, said.phones)


@pytest.mark.parametrize(
    "word", ["Vvedensky", "Tlaloc", "Kvasir", "Q'uq'umatz", "Ng", "Xzqyrl", "T'boli"]
)
def test_spellings_that_engines_have_no_rule_for_are_never_left_to_them(word: str) -> None:
    assert is_odd(word)


@pytest.mark.parametrize("word", ["Q'uq'umatz", "Q’uq’umatz", "Q'eqchi'", "Q'anjob'al"])
def test_a_q_before_an_apostrophe_is_a_k(word: str) -> None:
    sounds = to_ipa(suggest(word).phones)
    assert sounds.lstrip("ˈˌ").startswith("k")
    assert "kj" not in sounds
    assert not names_letters(word, suggest(word).phones)


def test_a_q_before_an_ending_stays_as_it_was() -> None:
    assert to_ipa(suggest("Tariq's").phones).endswith("riːks")


@pytest.mark.parametrize(
    "word", ["Wemmick", "Defarge", "Heathcliff", "O'Brien", "McGregor", "Renée"]
)
def test_ordinary_looking_names_are_left_to_them(word: str) -> None:
    assert not is_odd(word)


def test_every_engine_can_write_down_every_word() -> None:
    for row in WORDS:
        said = suggest(row["word"]).phones
        if said:
            for british in (True, False):
                assert espeak_ipa(said, british=british)
                assert espeak_input(said, british=british).isascii()
                assert xsampa(said, british=british).isascii()
            assert arpabet(said).isascii()
            assert SaidAs(0, 1, to_ipa(said)).ipa
