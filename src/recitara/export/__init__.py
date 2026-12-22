"""Writes finished audio files."""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.settings import OutputSettings
from recitara.ports import Progress


class FinishedChapter(Model):
    """A mastered chapter waiting to be encoded."""

    index: int
    title: str
    master: Path
    duration_s: float


def export_book(
    metadata: BookMetadata,
    chapters: Sequence[FinishedChapter],
    settings: OutputSettings,
    out_dir: Path,
    *,
    cover: Path | None = None,
    credits: str = "",
    progress: Progress | None = None,
) -> list[Path]:
    """Encode the chapters in every requested format and return the files written."""
    raise NotImplementedError
