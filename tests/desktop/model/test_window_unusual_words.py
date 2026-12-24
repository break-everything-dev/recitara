"""What a person reads in the list of names and unusual words."""

from recitara.contract.words import WordInfo
from recitara.desktop.model.unusual_words import (
    details,
    expected,
    in_order,
    is_listed,
    matching,
    row,
    spoken,
    summary,
)
from recitara.domain.book import Span
from recitara.domain.evidence import Basis
from recitara.domain.pronunciation import WordKind

SIOBHAN = WordInfo(
    written="Siobhán",
    kind=WordKind.NAME,
    said="shih-VAWN",
    ipa="ʃɪˈvɔːn",
    basis=Basis.INFERRED,
    sure=True,
    reason="the usual Irish name",
    origin="Irish",
    count=12,
    first=Span(chapter=2, start=10, end=17),
    sentence="Then Siobhán came in.",
)
ZORBLAX = WordInfo(
    written="Zorblax",
    kind=WordKind.NAME,
    said="ZOR-blaks",
    ipa="ˈzɔːrblæks",
    basis=Basis.DEFAULT,
    sure=False,
    count=1,
)
LETTERS = WordInfo(
    written="FBI",
    kind=WordKind.INITIALS,
    said="letter by letter",
    ipa="",
    basis=Basis.INFERRED,
    sure=True,
)


def test_the_list_says_how_much_there_is_to_do():
    assert summary([]).startswith("There are no names")
    assert summary([SIOBHAN]).startswith("1 word, none doubtful. Listen")
    assert summary([ZORBLAX, SIOBHAN]).startswith("2 words, 1 doubtful one. Listen")


def test_nothing_moves_while_somebody_works_on_the_list():
    assert in_order([ZORBLAX, SIOBHAN], []) == ["Zorblax", "Siobhán"]
    assert in_order([LETTERS, SIOBHAN, ZORBLAX], ["Zorblax", "Siobhán"]) == [
        "FBI",
        "Zorblax",
        "Siobhán",
    ]
    assert in_order([SIOBHAN], ["Zorblax", "Siobhán"]) == ["Siobhán"]


def test_a_word_is_found_without_its_accents_and_by_its_sound():
    words = [ZORBLAX, SIOBHAN]
    assert matching(words, " siobhan ") == [SIOBHAN]
    assert matching(words, "vawn") == [SIOBHAN]
    assert matching(words, "") == words
    assert is_listed(words, "zorblax")
    assert not is_listed(words, "Zor")


def test_a_row_does_not_pretend_to_know_what_is_left_to_the_voice():
    assert row(SIOBHAN)["said"] == "shih-VAWN"
    assert row(ZORBLAX)["said"] == "probably ZOR-blaks"
    assert (row(ZORBLAX)["known"], row(ZORBLAX)["doubtful"]) == ("Left to the voice", True)
    assert (row(ZORBLAX)["often"], row(SIOBHAN)["often"]) == ("1 time", "12 times")
    assert spoken(LETTERS) == "letter by letter"


def test_what_the_voice_can_tell_beforehand_is_shown_as_it_will_sound():
    heard = ZORBLAX.model_copy(update={"said": "ZOH-blaks", "by_voice": True})
    assert spoken(heard) == "ZOH-blaks"
    assert "This is how the voice reads it by itself." in details(heard)["about"]


def test_an_opened_word_says_where_it_stands_and_how_we_know():
    known = details(SIOBHAN)
    assert known["sentence"] == "Then Siobhán came in."
    assert known["about"] == ("Chapter 3  ·  The usual Irish name. Origin: Irish.  ·  /ʃɪˈvɔːn/")
    quoted = SIOBHAN.model_copy(update={"basis": Basis.DOCUMENTED, "quote": "she-VAWN, she said"})
    assert "The book says: “she-VAWN, she said”" in details(quoted)["about"]
    assert details(LETTERS)["typed"] == "", "nobody types this"


def test_a_decision_shows_before_the_service_has_answered():
    first, second = expected([ZORBLAX, SIOBHAN], "Zorblax", "zor-BLAKS")
    assert (first.said, first.basis, first.sure) == ("zor-BLAKS", Basis.USER, True)
    assert second == SIOBHAN
    assert expected([first], "Zorblax", "") == [first], "what it goes back to, only it knows"
