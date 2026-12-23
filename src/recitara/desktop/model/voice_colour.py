"""Gives every character a highlighter pen.

Twelve hues can be told apart; after that the same hues come back with another kind of
underline. Colour is only ever a help: the name is always written next to the line.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from recitara.domain.cast import Character, CharacterRole

HUES = (28, 250, 150, 318, 85, 195, 355, 278, 120, 55, 220, 300)
"""Neighbours in this order are far apart on the colour wheel, so leading parts never clash."""

UNDERLINES = ("solid", "dashed", "dotted", "double")


@dataclass(frozen=True)
class VoiceColour:
    """A pen: a hue, and how it underlines."""

    hue: int
    underline: str


VoiceColours = Mapping[str, VoiceColour]


def assign_colours(characters: Iterable[Character]) -> VoiceColours:
    """Give out the pens by number of lines.

    The narrator stays black on white: the book itself has no colour.
    """
    speaking = sorted(
        (c for c in characters if c.role is not CharacterRole.NARRATOR),
        key=lambda c: (-c.line_count, c.id),
    )
    return {
        character.id: VoiceColour(
            HUES[index % len(HUES)], UNDERLINES[index // len(HUES) % len(UNDERLINES)]
        )
        for index, character in enumerate(speaking)
    }
