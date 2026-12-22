"""Where a reader may stop."""

import random

import pytest

from recitara.render.sentences import halve, pieces, sentence_cuts, split_long


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        ("He went. She stayed.", 2),
        ("Mr. Otis met Mrs. Umney on St. James’s Street. It rained.", 2),
        ("“Oh! the horror,” he thought. Then nothing.", 2),
        ("Mr. Hiram B. Otis arrived.", 1),
        ("It was I. He knew.", 2),
        ("It cost 3.50 in the U.S. Army shop.", 1),
        ("He waited… Nobody came.", 2),
        ("He waited . . . and waited.", 1),
        ("“Is it you?” She turned. (It was not.) He left.", 4),
        ("What?! Never!", 2),
        ("No end at all", 1),
        ("", 0),
    ],
)
def test_sentences_end_where_a_reader_would_say_they_do(text: str, sentences: int) -> None:
    assert len(pieces(text, sentence_cuts(text))) == sentences


def test_long_sentences_break_at_the_strongest_mark_near_the_middle() -> None:
    text = (
        "The sky became suddenly overcast with clouds, a curious stillness held the air; "
        "a great flight of rooks passed silently, and some big drops of rain had fallen."
    )
    first, second = split_long(text, 100)
    assert first.endswith("air; ")
    assert second.startswith("a great")


def test_a_dash_between_words_is_a_place_to_stop_but_a_hyphen_is_not() -> None:
    assert halve("the old house—nobody lived there") == ["the old house—", "nobody lived there"]
    assert halve("blood-stains") == ["blood-stains"]


def test_splitting_never_loses_a_character_or_breaks_a_word() -> None:
    chance = random.Random(1)
    pool = "a I old Mr. house, ghost; terrible— blood-stain, wood “No,” said. what? (so) end!"
    words = pool.split()
    for _ in range(300):
        text = " ".join(chance.choice(words) for _ in range(chance.randint(1, 60)))
        limit = chance.randint(5, 120)
        parts = split_long(text, limit)
        assert "".join(parts) == text
        assert all(len(part) <= limit or len(part.split()) == 1 for part in parts)
        assert all(before[-1].isspace() for before in parts[:-1])
