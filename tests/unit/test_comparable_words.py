"""Two texts that sound the same must come out as the same words."""

import pytest

from recitara.speechtext import to_words


@pytest.mark.parametrize(
    ("page", "transcript"),
    [
        ("in 1575. Sir Simon", "in fifteen seventy five Sir Simon"),
        ("out of £50,000 at Crockford’s", "out of 50,000 pounds at Crockford's"),
        ("West 53d Street", "west 53rd street"),
        ("Mr. Hiram B. Otis", "Mister Hiram B Otis"),
        ("E. F. Benson", "E.F. Benson"),
        ("half-past ten to-day", "Half past 10 today."),
        ("the grey colour of honour", "The gray color of honor."),
        ("he realised the theatre was marvellous", "He realized the theater was marvelous"),
        ("his _début_, Cæsar", "his debut Caesar"),
        ("“Don’t!”", "Don't"),
        ("at 10 o’clock", "at 10:00"),
        ("Chapter IV", "Chapter 4"),
    ],
)
def test_page_and_transcript_agree(page: str, transcript: str) -> None:
    assert to_words(page) == to_words(transcript)


def test_everyday_words_are_not_respelt() -> None:
    text = "four hours of promises and surprise our unwise tourists advised raised flour precisely"
    assert to_words(text) == text.split()


def test_punctuation_alone_has_no_words() -> None:
    assert to_words("— * * * “…”") == []
