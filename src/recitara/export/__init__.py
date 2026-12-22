"""Writes finished audio files."""

import tempfile
from collections.abc import Sequence
from pathlib import Path

from recitara.domain.book import BookMetadata
from recitara.domain.settings import OutputSettings
from recitara.export.job import Job
from recitara.export.model import FinishedChapter
from recitara.export.sidecars import write_sidecars
from recitara.ports import NullProgress, Progress, RecitaraError

__all__ = ["FinishedChapter", "export_book"]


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
    if not chapters or not settings.formats:
        raise RecitaraError("There is nothing to export: no finished chapters or no format.")
    if settings.bit_depth not in (16, 24):
        raise RecitaraError("The bit depth must be 16 or 24.")
    if cover and not cover.is_file():
        raise RecitaraError(f"The cover picture {cover.name} does not exist.")
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="recitara-export-") as scratch:
        job = Job(metadata, chapters, settings, out_dir, Path(scratch), cover)
        outputs = job.run(progress or NullProgress())
    written = [path for files in outputs.values() for path in files]
    return written + write_sidecars(out_dir, metadata, chapters, job.masters, outputs, credits)
