"""Performs a chapter: utterances, pauses, timeline, mix, master."""

from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.clip import AudioClip
from recitara.domain.report import ChapterReport
from recitara.domain.script import ChapterScript
from recitara.domain.settings import ProductionSettings
from recitara.ports import Progress, Recogniser, SoundLibrary, SpeechEngine
from recitara.speechtext import Lexicon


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


def render_chapter(
    chapter: Chapter,
    script: ChapterScript,
    cast: Cast,
    settings: ProductionSettings,
    *,
    engine: SpeechEngine,
    sounds: SoundLibrary | None,
    recogniser: Recogniser | None,
    target: Path,
    cache_dir: Path,
    lexicon: Lexicon | None = None,
    progress: Progress | None = None,
) -> RenderedChapter:
    """Render one chapter to a lossless master at ``target`` (FLAC)."""
    raise NotImplementedError


def render_segment(
    chapter: Chapter,
    script: ChapterScript,
    segment_id: str,
    cast: Cast,
    settings: ProductionSettings,
    *,
    engine: SpeechEngine,
    cache_dir: Path,
    lexicon: Lexicon | None = None,
) -> AudioClip:
    """Render a single segment, dry, exactly as it would sound in the chapter."""
    raise NotImplementedError
