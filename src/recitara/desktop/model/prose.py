"""Places in the text of a chapter."""

from typing import NamedTuple


class TextRange(NamedTuple):
    """A stretch of a chapter's text, in characters."""

    start: int
    end: int
