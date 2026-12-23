"""The notation, its respelling for people, and how alike two pronunciations are."""

import pytest

from recitara.pronunciation.likeness import RIGHT, distance
from recitara.pronunciation.notations import arpabet, espeak_input, espeak_ipa
from recitara.pronunciation.plain_spelling import plain_spelling
from recitara.pronunciation.respelling import read_respelling, respelling
from recitara.pronunciation.sayable import made_sayable
from recitara.pronunciation.sounds import UnreadableSoundsError, parse, to_ipa


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("/hɚˈmaɪəni/", "hərˈmaɪəni"),
        ("[ʃɪ'vɔ:n]", "ʃɪˈvɔːn"),
        ("t͡ʃaɪˈkɒfski", "tʃaɪˈkɒfski"),
        ("bˈætmæn", "ˈbætmæn"),
        ("ˈɡøːtə", "ˈɡɜːtə"),
        ("skwɛr", "skwɛər"),
        ("mɔ̃", "mɒ̃"),
        ("həm", "həm"),
        ("ʃ", "ʃ"),
    ],
)
def test_many_ways_of_writing_a_sound_become_one(written: str, stored: str) -> None:
    assert to_ipa(parse(written)) == stored
    assert to_ipa(parse(stored)) == stored


@pytest.mark.parametrize("text", ["", "//", "42", "Σίβυλλα"])
def test_what_is_no_phonetic_script_is_refused(text: str) -> None:
    with pytest.raises(UnreadableSoundsError):
        parse(text)


@pytest.mark.parametrize(
    ("ipa", "people"),
    [
        ("hərˈmaɪəni", "her-MY-uh-nee"),
        ("ʃɪˈvɔːn", "shih-VAWN"),
        ("wəˈhɑːkə", "wuh-HAH-kuh"),
        ("ˈɡɪldərɔɪ", "GHIL-duh-roy"),
        ("ˈtʃʌmli", "CHUM-lee"),
        ("riːs", "reess"),
    ],
)
def test_people_see_syllables_and_can_type_them(ipa: str, people: str) -> None:
    assert respelling(parse(ipa)) == people
    if "-" in people:
        assert distance(read_respelling(people) or (), parse(ipa)) == 0


@pytest.mark.parametrize("text", ["Shivawn", "foo-", "42-x", "a b"])
def test_what_does_not_follow_the_key_is_not_mistaken_for_it(text: str) -> None:
    assert read_respelling(text) is None


def test_an_accent_is_no_mistake_and_a_wrong_consonant_is() -> None:
    boston, london = parse("hɚˈmaɪəni"), parse("həˈmaɪənɪ")
    assert distance(boston, london) < RIGHT
    assert distance(parse("ˈʃaʊbɑːn"), parse("ʃɪˈvɔːn")) > 1
    assert distance(parse("ˈhɜːmɪˌoʊni"), parse("hərˈmaɪəni")) >= RIGHT


def test_a_neutral_vowel_goes_only_where_nobody_could_do_without() -> None:
    assert to_ipa(made_sayable(parse("kvɑːs"))) == "kvɑːs"
    assert to_ipa(made_sayable(parse("ŋ"))) == "əŋ"
    assert to_ipa(made_sayable(parse("vlkprst"))).count("ə") == 2


def test_every_engine_gets_its_own_notation_and_accent() -> None:
    sounds = parse("ˈmɑːrnər")
    assert espeak_ipa(sounds, british=True) == "mˈɑːnə"
    assert espeak_ipa(sounds, british=False) == "mˈɑːɹnɚ"
    assert espeak_input(sounds, british=True) == "m'A:n@"
    assert arpabet(sounds) == "m aa1 r n ax0 r"
    assert plain_spelling("hərˈmaɪəni") == "her-my-uh-nee"
