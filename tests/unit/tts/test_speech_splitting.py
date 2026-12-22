import pytest

from recitara.tts.text import split_text, with_ending

LONG = (
    "“Do you hear me?” cried the old man; and then, since nobody answered, he went on, "
    "slowly, down the hill. The rain had stopped. Nobody saw him again…"
)


def words(pieces: list[str]) -> list[str]:
    return " ".join(pieces).split()


def test_short_text_stays_whole() -> None:
    assert split_text("  Good night.  ", 100) == ["Good night."]


@pytest.mark.parametrize("limit", [20, 45, 90, 140])
def test_every_word_survives_in_order_and_every_piece_fits(limit: int) -> None:
    pieces = split_text(LONG, limit)
    assert words(pieces) == LONG.split()
    assert all(len(piece) <= limit for piece in pieces)


def test_cuts_between_sentences_and_keeps_the_closing_quote_with_its_sentence() -> None:
    assert split_text("“Is it you?” She stood quite still.", 25) == [
        "“Is it you?”",
        "She stood quite still.",
    ]


def test_prefers_a_clause_to_the_middle_of_one() -> None:
    pieces = split_text("He came home late, and he said nothing at all to his wife", 45)
    assert pieces == ["He came home late,", "and he said nothing at all to his wife"]


def test_a_single_endless_word_is_cut_rather_than_lost() -> None:
    assert "".join(split_text("a" * 95, 30)) == "a" * 95


@pytest.mark.parametrize(
    ("written", "sent"),
    [
        ("BY", "BY."),
        ("“Stop”", "“Stop”."),
        ("said he,", "said he,"),
        ("Stop!", "Stop!"),
        ("“Is it you?”", "“Is it you?”"),
        ("He paused —", "He paused —"),
        ("* * *", "* * *"),
    ],
)
def test_text_that_just_stops_gets_an_ending(written: str, sent: str) -> None:
    assert with_ending(written) == sent


def test_a_piece_that_goes_on_does_not_sound_like_the_end() -> None:
    assert with_ending("and he went", is_last=False) == "and he went,"
