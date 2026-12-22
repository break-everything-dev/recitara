"""Turns text into a cast and a script."""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.base import Model
from recitara.domain.book import Book
from recitara.domain.cast import Cast
from recitara.domain.script import ChapterScript
from recitara.ports import LanguageModel, Progress


class Analysis(Model):
    """What we learnt from reading the book."""

    cast: Cast
    scripts: tuple[ChapterScript, ...]


def analyse_book(
    book: Book,
    model: LanguageModel | None,
    *,
    existing_cast: Cast | None = None,
    chapters: Sequence[int] | None = None,
    cache_dir: Path | None = None,
    progress: Progress | None = None,
) -> Analysis:
    """Read the whole book and work out who speaks, how, and what is heard.

    Without a ``model`` a rule-based reading is used: good at quotation marks and
    'said Alice', blind to everything subtler. ``existing_cast`` is a cast carried over
    from an earlier book or an earlier run; its characters keep their ids and anything the
    user decided. ``chapters`` limits which scripts are produced, not which are read.
    """
    raise NotImplementedError
