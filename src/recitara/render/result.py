"""What rendering a chapter gives back."""

from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.report import ChapterReport


class TimelineEntry(Model):
    """When a segment is heard, so a player can follow along with the text."""

    segment_id: str
    start_s: float
    end_s: float


class SoundCredit(Model):
    """A sound that was used, for the credits file."""

    title: str
    author: str
    licence: str
    source_url: str


class RenderedChapter(Model):
    """A mastered chapter on disk and everything known about it."""

    chapter: int
    path: Path
    duration_s: float
    timeline: tuple[TimelineEntry, ...]
    report: ChapterReport
    credits: tuple[SoundCredit, ...] = ()
