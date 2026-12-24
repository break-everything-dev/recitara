"""Finding the known words in a line, with their endings, and carrying the marks along."""

import pytest

from recitara.pronunciation.marking import Glossary, sounds_between, with_s
from recitara.speechtext import PlacedSound

SOUNDS = {"Siobhán": "ʃɪˈvɔːn", "Morlock": "ˈmɔːrlɒk", "munnot": "ˈmʌnət", "Finch": "fɪntʃ"}


def said(text: str) -> dict[str, str]:
    return {text[m.start : m.end]: m.ipa for m in Glossary(SOUNDS).in_text(text)}


def test_a_word_is_found_with_its_possessive_and_its_plural() -> None:
    assert said("Siobhán’s dog saw two Morlocks.") == {
        "Siobhán’s": "ʃɪˈvɔːnz",
        "Morlocks": "ˈmɔːrlɒks",
    }


def test_case_matters_for_names_only() -> None:
    assert said("MUNNOT! Munnot, munnot.") == dict.fromkeys(
        ("MUNNOT", "Munnot", "munnot"), "ˈmʌnət"
    )
    assert said("a finch") == {}


def test_parts_of_a_hyphenated_word_are_found_and_parts_of_a_word_are_not() -> None:
    assert said("the Siobhán-like voice of Morlockson") == {"Siobhán": "ʃɪˈvɔːn"}


@pytest.mark.parametrize(
    ("ipa", "plural"), [("fɪntʃ", "ˈfɪntʃɪz"), ("ˈmɔːrlɒk", "ˈmɔːrlɒks"), ("ʃɪˈvɔːn", "ʃɪˈvɔːnz")]
)
def test_an_s_sounds_as_english_wants_it(ipa: str, plural: str) -> None:
    assert with_s(ipa) == plural


def test_a_word_with_two_readings_is_marked_in_its_place_only() -> None:
    page = "I read what you read."
    places = [PlacedSound(chapter=2, start=119, written="read", ipa="rɛd")]
    glossary = Glossary({}, places)
    marks = glossary.in_line(page, page, 2, 100)
    assert [(m.start, m.ipa, m.respelling) for m in marks] == []
    places = [PlacedSound(chapter=2, start=116, written="read", ipa="rɛd")]
    marks = Glossary({}, places).in_line(page, page, 2, 100)
    assert [(page[m.start : m.end], m.start, m.ipa) for m in marks] == [("read", 16, "rɛd")]
    assert Glossary({}, places).in_line(page, page, 3, 100) == ()


def test_marks_follow_a_line_that_is_cut_in_two() -> None:
    line = "Then Siobhán laughed, and a Morlock wept."
    marks = Glossary(SOUNDS).in_text(line)
    cut = line.index("and")
    second = sounds_between(marks, cut, len(line))
    assert [line[cut:][m.start : m.end] for m in second] == ["Morlock"]
