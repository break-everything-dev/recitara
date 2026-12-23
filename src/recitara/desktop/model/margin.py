"""Notes in a margin sit next to the line they belong to, and make room for each other."""

from collections.abc import Iterable
from typing import NamedTuple


class MarginNote(NamedTuple):
    """A note, where it would like to be, and how high it is."""

    id: str
    top: float
    height: float


def stack_notes(notes: Iterable[MarginNote], gap: float) -> dict[str, float]:
    """Move notes down where they would overlap; their order never changes."""
    places, free = {}, float("-inf")
    for note in sorted(notes, key=lambda n: n.top):
        places[note.id] = max(note.top, free)
        free = places[note.id] + note.height + gap
    return places
