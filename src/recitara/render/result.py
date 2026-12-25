"""What rendering a chapter gives back."""

from pathlib import Path

from recitara.contract.projects import TimelineEntry
from recitara.domain.base import Model
from recitara.domain.report import ChapterReport


class SoundCredit(Model):
    """A sound that was used, for the credits file."""

    title: str
    author: str
    licence: str
    source_url: str
    server: str = ""
    """Where the file was downloaded from, which need not be where its page is."""


class RenderedChapter(Model):
    """A mastered chapter on disk and everything known about it."""

    chapter: int
    path: Path
    duration_s: float
    timeline: tuple[TimelineEntry, ...]
    report: ChapterReport
    credits: tuple[SoundCredit, ...] = ()
