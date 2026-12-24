"""Finds the line that is being recorded, from the few words the service mentions."""

import re
from dataclasses import dataclass

from recitara.domain.book import Chapter
from recitara.domain.script import ChapterScript, Segment

_LONGEST = 240
"""About as much as fits on the page in large type."""


@dataclass(frozen=True)
class LiveLine:
    """What is being said, and the line of the script it belongs to, if we know it."""

    text: str
    segment: Segment | None = None


def _squeeze(text: str) -> str:
    return " ".join(text.split())


def live_line(
    opening: str, chapter: Chapter | None, script: ChapterScript | None
) -> LiveLine | None:
    """Grow the first words of a line back into whole sentences, and into who says them.

    The service sends the first words, followed by " …" if there are more.
    """
    words = _squeeze(re.sub(r"\s*…$", "", opening))
    if not words:
        return None
    if chapter and script:
        for segment in script.segments:
            whole = _squeeze(chapter.slice(segment.start, segment.end))
            start = whole.find(words)
            if start >= 0:
                return LiveLine(_some_sentences(whole[start:]), segment)
    return LiveLine(opening)


def _some_sentences(text: str) -> str:
    """Cut a long passage after the last sentence that fits."""
    if len(text) <= _LONGEST:
        return text
    fitting = re.match(r".*[.!?;][\"'”’)]*(?=\s)", text[:_LONGEST], re.DOTALL)
    return fitting[0] if fitting else f"{text[: text.rfind(' ', 0, _LONGEST)]} …"
