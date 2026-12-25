"""Places in the text of a chapter, and lines somebody should look at."""

import re
from typing import NamedTuple

from recitara.contract.errors import InvalidChangeError
from recitara.domain.evidence import Basis
from recitara.domain.script import Segment

_WORD = re.compile(r"[^\W_](?:(?:[^\W_]|['’-])*[^\W_])?")
_SURE_ENOUGH = 0.6
"""Below this the scan was closer to guessing than to knowing."""


class TextRange(NamedTuple):
    """A stretch of a chapter's text, in characters."""

    start: int
    end: int


def words_of(text: str, where: TextRange) -> list[TextRange]:
    """Return the words of a stretch of text, as offsets into the whole."""
    return [TextRange(m.start(), m.end()) for m in _WORD.finditer(text, where.start, where.end)]


def place_of(said: str, text: str, line: TextRange) -> TextRange:
    """Find words in a line, whatever their capitals and the marks between them.

    Without any words it is the first one of the line, so that a sound starts with it.
    """
    words = words_of(text, line)
    wanted = [w.casefold() for w in _WORD.findall(said)]
    if not wanted:
        return words[0] if words and not said.strip() else line
    spoken = [text[w.start : w.end].casefold() for w in words]
    for first in range(len(words) - len(wanted) + 1):
        if spoken[first : first + len(wanted)] == wanted:
            return TextRange(words[first].start, words[first + len(wanted) - 1].end)
    whole = " ".join(text[line.start : line.end].split())
    raise InvalidChangeError(f"“{said}” is not in this line: {whole}")


def needs_check(segment: Segment) -> bool:
    """Whether somebody should look at who says this line."""
    return segment.speaker_basis is not Basis.USER and segment.speaker_confidence < _SURE_ENOUGH
