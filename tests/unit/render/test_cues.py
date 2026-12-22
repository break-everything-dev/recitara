"""Which sounds are the same, and how many a listener can take."""

import pytest

from recitara.domain.script import Ambience
from recitara.render.cues import matching, same_sound


@pytest.mark.parametrize(
    ("ambience", "mention", "same"),
    [
        ("rustling leaves", "Rustling leaves", True),
        ("rustling leaves in a forest", "leaves rustling", True),
        ("wind", "howling wind", True),
        ("heavy rain on windows", "rain", True),
        ("rain and distant thunder", "thunder", False),
        ("rain and distant thunder", "distant thunder and rain", True),
        ("wind", "window", False),
        ("sea waves", "church bell", False),
        ("the", "a", False),
    ],
)
def test_descriptions_are_compared_by_meaning(ambience: str, mention: str, same: bool) -> None:
    assert same_sound(ambience, mention) is same


def test_the_first_matching_background_is_the_one_that_swells() -> None:
    background = (Ambience(sound="crackling fire"), Ambience(sound="wind in the chimney"))
    assert matching(background, "wind") is background[1]
    assert matching(background, "owl") is None
