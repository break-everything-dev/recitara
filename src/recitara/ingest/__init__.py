"""Reads book files into the canonical text."""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.book import Book
from recitara.ports import Progress


class IngestOptions(Model):
    """Choices about how files are read."""

    chapter_pattern: str = ""
    """Regular expression for chapter headings. Empty means: detect them."""
    read_footnotes: bool = False
    read_captions: bool = False
    title: str = ""
    author: str = ""


def load_book(
    paths: Sequence[Path],
    *,
    options: IngestOptions | None = None,
    progress: Progress | None = None,
) -> Book:
    """Read one file, several files (one per chapter) or a folder into a ``Book``."""
    raise NotImplementedError
