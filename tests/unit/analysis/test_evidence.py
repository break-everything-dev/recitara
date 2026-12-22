"""Quotations count only when the book really contains them."""

import pytest
from analysis_books import book_of

from recitara.analysis.evidence import locate
from recitara.analysis.passages import BookIndex, in_chunks

BOOK = book_of(
    "Miss Virginia was a little girl of fifteen, lithe and lovely as a fawn.\n\n"
    "“I don’t care,” she cried — and was not at all afraid of the cold.\n\n"
    "> The hills\n> were old and grey\n> at dawn.",
    "The old housekeeper said it in a low, mysterious voice.",
)
INDEX = BookIndex(BOOK)


@pytest.mark.parametrize(
    ("quote", "near", "found"),
    [
        ("a little girl of fifteen", 1, "a little girl of fifteen"),
        ("a little girl of fifteen", 3, "a little girl of fifteen"),
        ('"I don\'t care," she cried -- and', 2, "I don’t care,” she cried — and"),
        ("were OLD and\n grey", 3, "were old and grey"),
        ("a little girl ... as a fawn", 1, "a little girl of fifteen, lithe and lovely as a fawn"),
        ("Miss Virginia was a small girl of fifteen, lithe and lovely", 1,
         "Miss Virginia was a little girl of fifteen, lithe and lovely"),
    ],
)  # fmt: skip
def test_finds_what_is_there_and_returns_the_books_own_words(
    quote: str, near: int, found: str
) -> None:
    evidence = locate(quote, INDEX, near)
    assert evidence is not None
    assert evidence.quote == found
    chapter = BOOK.chapters[evidence.span.chapter]
    assert chapter.slice(evidence.span.start, evidence.span.end) == found


@pytest.mark.parametrize(
    ("quote", "near"),
    [
        ("a tall woman of forty", 1),
        ("and was at all afraid of the cold", 2),  # drops the "not"
        ("...", 1),
        ("a little girl of fifteen", 99),
    ],
)
def test_does_not_find_what_is_not_there(quote: str, near: int) -> None:
    assert locate(quote, INDEX, near) is None


def test_a_word_inside_another_word_is_not_a_find() -> None:
    assert locate("old", BookIndex(book_of("It was a cold night, and he told her so.")), 1) is None


def test_the_line_is_exact_where_line_breaks_are_kept() -> None:
    evidence = locate("at dawn", INDEX, 3)
    assert evidence is not None
    assert evidence.source.line == 7


def test_chunks_respect_the_limit_and_overlap() -> None:
    chunks = list(in_chunks([3, 3, 3, 9, 1, 1], lambda n: n, 6, overlap=1))
    assert chunks == [[3, 3], [3, 3], [3], [9], [1, 1]]


def test_chunks_always_advance() -> None:
    assert list(in_chunks([5, 5, 5], lambda n: n, 1, overlap=3)) == [[5], [5], [5]]
