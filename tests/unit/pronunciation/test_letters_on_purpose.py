"""Letters that a page means as letters are named, and those of words never are."""

import re

import pytest
from pronunciation_set import rows

from recitara.ports import SaidAs
from recitara.pronunciation.lettering import letters_in, names_letters
from recitara.pronunciation.marking import Glossary
from recitara.pronunciation.sounds import parse, to_ipa
from recitara.speechtext import to_spoken

SENTENCES = rows("letters.tsv")


def targets(sentence: str) -> tuple[str, list[str]]:
    """Return the sentence as the voice gets it, and the words that stand between asterisks."""
    return to_spoken(sentence.replace("*", "")), [
        to_spoken(word) for word in re.findall(r"\*([^*]+)\*", sentence)
    ]


@pytest.mark.parametrize("row", [row for row in SENTENCES if row["kind"] == "letters"])
def test_what_is_meant_as_letters_is_found_and_named(row: dict[str, str]) -> None:
    line, wanted = targets(row["sentence"])
    found = {line[one.start : one.end]: to_ipa(one.phones) for one in letters_in(line)}
    for word, sounds in zip(wanted, row["sounds"].split("|"), strict=True):
        if len(word) > 1 or word == "A":  # Any voice can say a single X.
            assert found[word.rstrip(".")] == to_ipa(parse(sounds))


@pytest.mark.parametrize("row", [row for row in SENTENCES if row["kind"] != "letters"])
def test_words_that_look_like_letters_stay_words(row: dict[str, str]) -> None:
    line, wanted = targets(row["sentence"])
    assert not {line[one.start : one.end] for one in letters_in(line)} & set(wanted)


def told(page: str, **known: str) -> list[tuple[str, str, str]]:
    line = to_spoken(page)
    marks = Glossary(known).in_line(line, page, 0, 0)
    return [(line[mark.start : mark.end], mark.ipa, mark.respelling) for mark in marks]


@pytest.mark.parametrize(
    ("page", "marks"),
    [
        ("Mind your Ps and Q's.", [("Ps", "piːz", "P's"), ("Q's", "kjuːz", "")]),
        ("“C-A-T,” she said.", [("A", "eɪ", "")]),
        ("“S-i-o-b-h-á-n.”", [("á", "eɪ", "A")]),
        ("The BBC and the USA.", [("USA", "juː ɛs eɪ", "")]),
        ("He got an A.", [("A", "eɪ", "")]),
        ("A man had a cat.", []),
        ("‘He has two PhDs’", [("PhDs", "piː eɪtʃ diːz", "")]),
        ("Dreams As Old As Time, Ps. 23", []),
        ("So did I, a poor man.", []),
        ("“C.A.T. is no animal.”", [("A", "eɪ", "")]),
    ],
)
def test_voices_are_told_only_what_they_would_get_wrong(
    page: str, marks: list[tuple[str, str, str]]
) -> None:
    assert told(page) == marks


@pytest.mark.parametrize(
    ("page", "marks"),
    [
        ("“N-n-no.”", [("N-n", "nənə", "nuh-nuh")]),
        ("“Th-that is th-thin.”", [("Th", "ðə", "the"), ("th", "θə", "thuh")]),
        ("“C-c-come to the c-city, y-you!”", [
            ("C-c", "kəkə", "kuh-kuh"), ("c", "sə", "suh"), ("y", "jə", "yuh"),
        ]),
        ("Kr-r-rang! went the b-bell", [("Kr-r", "krərə", "kruh-ruh"), ("b", "bə", "buh")]),
        ("“Sh-she s-said.”", [("Sh", "ʃə", "shuh"), ("s", "sə", "suh")]),
        ("On D-Day an S-shaped re-entry", []),
    ],
)  # fmt: skip
def test_a_stammer_is_told_as_sounds_and_the_word_is_left_alone(
    page: str, marks: list[tuple[str, str, str]]
) -> None:
    said = [(word, ipa.replace("ˈ", ""), respelling) for word, ipa, respelling in told(page)]
    assert said == marks


def test_what_the_user_says_about_a_word_goes_before_its_letters() -> None:
    assert told("Two TVs.", TVs="ˈtɛliz") == [("TVs", "ˈtɛliz", "tel-eez")]


def test_other_languages_are_left_alone() -> None:
    marks = Glossary({}, language="de").in_line("Die CDs und Ps", "Die CDs und Ps", 0, 0)
    assert marks == ()


@pytest.mark.parametrize(
    ("word", "said"),
    [
        ("Kvasir", "ˈkeɪˈvæsɪər"),
        ("vlkoslak", "ˌviːˈɛlˈkɑːslæk"),
        ("Tchaikovsky", "ˈtiːtʃeɪˈkɑːvski"),
        ("Krk", "ˌkeɪˌɑːrˈkeɪ"),
        ("Nguyen", "ˈɛndʒiːjuːwaɪiːɛn"),
        ("Pfft", "ˌpiːˌɛfˌɛfˈtiː"),
    ],
)
def test_a_reading_that_names_letters_is_recognised(word: str, said: str) -> None:
    assert names_letters(word, parse(said))


@pytest.mark.parametrize(
    ("word", "said"),
    [
        ("Caoimhe", "ˈkiːvə"),
        ("Bhima", "ˈbiːmə"),
        ("Peter", "ˈpiːtər"),
        ("Emma", "ˈɛmə"),
        ("Deedee", "ˈdiːdiː"),
        ("Ptolemy", "ˈtɒləmi"),
        ("Kay", "ˈkeɪ"),
    ],
)
def test_a_name_that_only_begins_like_a_letter_is_not_one(word: str, said: str) -> None:
    assert not names_letters(word, parse(said))


def test_the_marks_say_that_they_are_no_words() -> None:
    line = "Mind your Ps, Siobhán"
    marks = Glossary({"Siobhán": "ʃɪˈvɔːn"}).in_line(line, line, 0, 0)
    assert [mark.on_purpose for mark in marks] == [True, False]
    assert marks[0] == SaidAs(10, 12, "piːz", "P's", on_purpose=True)
