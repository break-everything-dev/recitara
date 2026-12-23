"""Cuts a stretch of text where its look changes: italics, sounds, and what is heard now."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import NamedTuple

from recitara.desktop.model.typeset import typeset
from recitara.domain.book import Chapter
from recitara.domain.script import SoundCue


class TextRange(NamedTuple):
    """A stretch of a chapter's text, in characters."""

    start: int
    end: int


@dataclass(frozen=True)
class Piece:
    """Words that look the same."""

    start: int
    text: str
    emphasis: bool = False
    cue: str | None = None
    """The sound this piece mentions."""
    heard: bool = False
    """Whether these words are being spoken right now."""


def pieces_of(
    chapter: Chapter,
    start: int,
    end: int,
    cues: Sequence[SoundCue] = (),
    heard: TextRange | None = None,
) -> list[Piece]:
    """Return the pieces between two offsets, dressed for display."""
    edges = [
        *(edge for e in chapter.emphasis for edge in (e.start, e.end)),
        *(edge for cue in cues for edge in (cue.at, cue.until)),
        *(heard or ()),
    ]
    cuts = [start, *sorted({edge for edge in edges if start < edge < end}), end]
    return [
        Piece(
            start=at,
            text=typeset(chapter.text[at:until], chapter.text[at - 1] if at else ""),
            emphasis=any(e.start <= at < e.end for e in chapter.emphasis),
            cue=next((cue.id for cue in cues if cue.at <= at < cue.until), None),
            heard=heard is not None and heard.start <= at < heard.end,
        )
        for at, until in pairwise(cuts)
    ]
