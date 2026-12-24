"""Dresses plain punctuation for display: curly quotes and real dashes.

Only the look changes. What is read aloud, and every offset, still refers to the text as it is
in the file.
"""

import re
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass

_OPENS_AFTER = re.compile(r"[\s(\[{—–\-“‘\"']")
_MARK = re.compile(r"[\"']")
_CURLY = {'"': "“”", "'": "‘’"}
_CLIPPED = re.compile(r"'(?:[Ee]m|[Tt](?:is|was|were|will|would)|cause|bout|neath|gainst|til)\b")
"""Words that have lost their beginning. The mark stands for it and opens nothing."""


def typeset(text: str, before: str = "") -> str:
    """Return the text as a printer would set it.

    ``before`` is the character in front of the slice, which decides whether a quotation mark
    opens or closes.
    """
    text = text.replace("--", "—")

    def curl(mark: re.Match[str]) -> str:
        previous = text[mark.start() - 1] if mark.start() else before
        opens = not previous or bool(_OPENS_AFTER.match(previous))
        opens = opens and not _CLIPPED.match(text, mark.start())
        return _CURLY[mark.group()][0 if opens else 1]

    return _MARK.sub(curl, text)


@dataclass(frozen=True)
class Dressed:
    """Typeset text that remembers where in the plain text each of its characters stands."""

    text: str
    places: Sequence[int]
    """For every position in the shown text the one in the plain text, and the end of both.

    Positions are counted as Qt does, where a character outside of the basic plane counts twice.
    """

    def plain(self, shown: int) -> int:
        """Turn a position in the shown text into one in the plain text."""
        return self.places[max(0, min(shown, len(self.places) - 1))]

    def shown(self, plain: int) -> int:
        """Turn a position in the plain text into one in the shown text."""
        return min(bisect_left(self.places, plain), len(self.places) - 1)


def dress(text: str) -> Dressed:
    """Typeset a paragraph, and keep the way back into the file's text.

    Only dashes change their length: two characters become one.
    """
    shown = typeset(text)
    places: list[int] = []
    if max(shown, default="") <= "\uffff":
        offset = 0
        for dash in re.finditer("--", text):
            places += range(offset, dash.start() + 1)
            offset = dash.end()
        return Dressed(shown, [*places, *range(offset, len(text) + 1)])
    offset = 0
    for letter in shown:
        places += [offset] * (2 if letter > "\uffff" else 1)
        offset += 2 if text.startswith("--", offset) else 1
    return Dressed(shown, [*places, len(text)])
