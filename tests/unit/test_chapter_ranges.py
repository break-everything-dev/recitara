"""Chapters as people write them down."""

import pytest

from recitara.contract.editing.chapters import chapters_meant, in_ranges
from recitara.contract.errors import InvalidChangeError


@pytest.mark.parametrize(
    ("text", "indexes"),
    [("3", (2,)), ("1-3,7", (0, 1, 2, 6)), (" 2 - 3 , 3 ", (1, 2)), ("5-5", (4,))],
)
def test_ranges_and_single_chapters_can_be_mixed(text: str, indexes: tuple[int, ...]) -> None:
    assert chapters_meant(text) == indexes


@pytest.mark.parametrize("text", ["", "0", "3-1", "one", "1-", "1,,2"])
def test_anything_else_is_told_how_to_write_it(text: str) -> None:
    with pytest.raises(InvalidChangeError, match=r"Write 3 or 1-3,7\."):
        chapters_meant(text)


@pytest.mark.parametrize("indexes", [(), (4,), (0, 1, 2, 6), (0, 2, 4)])
def test_what_is_written_can_be_read_again(indexes: tuple[int, ...]) -> None:
    text = in_ranges(reversed(indexes))
    assert (chapters_meant(text) if text else ()) == indexes


def test_neighbours_become_a_range() -> None:
    assert in_ranges({6, 0, 1, 2}) == "1-3, 7"
