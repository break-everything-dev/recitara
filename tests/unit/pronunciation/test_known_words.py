"""Which words are left alone, and what is made of the others without anybody's help."""

import pytest

from recitara.pronunciation.dictionary import english
from recitara.pronunciation.known import is_common, is_known
from recitara.pronunciation.origins import read_by_origin
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import to_ipa
from recitara.pronunciation.suggesting import suggest


@pytest.mark.parametrize(
    "word",
    [
        "the",
        "unhappily",
        "candlelight",
        "honour",
        "colours",
        "couldn't",
        "o'er",
        "whilst",
        "goin'",
        "runnin'",
        "Watson's",
        "travelled",
        "neighbourly",
        "Worcester",
        "colonel",
    ],
)
def test_ordinary_words_and_what_is_made_of_them_are_known(word: str) -> None:
    assert is_known(word)


@pytest.mark.parametrize("word", ["Defarge", "Helsing", "munnot", "ootiful", "Mowgli", "Gwendolen"])
def test_names_and_dialect_are_not(word: str) -> None:
    assert not is_known(word)


def test_surnames_do_not_pass_for_the_parts_of_a_compound() -> None:
    assert is_known("lamplight")
    assert not is_known("Glubbdubdrib")


def test_common_words_come_from_books_and_not_from_the_telephone_directory() -> None:
    assert is_common("window")
    assert not is_common("watson")


@pytest.mark.parametrize(
    ("word", "said"),
    [
        ("colonel", "ˈkɜːrnəl"),
        ("worcester", "ˈwʊstər"),
        ("hermione", "hərˈmaɪəni"),
        ("sorry", "ˈsɒri"),
        ("tune", "tjuːn"),
    ],
)
def test_the_dictionary_speaks_for_british_and_american_readers(word: str, said: str) -> None:
    assert to_ipa(english().readings(word)[0]) == said


@pytest.mark.parametrize(
    ("word", "origin", "said"),
    [
        ("Zdzisław", "Polish", "ZDZIH-swaf"),
        ("Xiaoling", "Chinese", "shyow-LEENG"),
        ("Themistocles", "Greek", "thih-MISS-to-kleez"),
    ],
)
def test_a_telling_spelling_is_read_by_the_rules_of_its_language(
    word: str, origin: str, said: str
) -> None:
    name, phones = read_by_origin(word)[0]
    assert name == origin
    assert suggest(word).origin == origin
    assert respelling(phones)


def test_a_drawn_out_word_is_the_word() -> None:
    assert suggest("Nooooo").reason.startswith("“no”")
    assert to_ipa(suggest("pleeease").phones) == "pliːz"


def test_a_guess_admits_how_good_it_is() -> None:
    assert suggest("Wemmick").confidence > suggest("Buldeo").confidence
