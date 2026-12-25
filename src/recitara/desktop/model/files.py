"""Turns whatever was dropped or chosen into a list of book files."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePath

from recitara.contract.wording.format import count, join

ACCEPTED = (".epub", ".txt", ".md", ".html", ".htm", ".xhtml", ".docx", ".pdf")


@dataclass(frozen=True)
class Selection:
    """What will be read, and what was set aside, so that nobody wonders where it went."""

    files: tuple[PurePath, ...] = ()
    ignored: tuple[PurePath, ...] = ()


def is_book_file(path: PurePath, below: PurePath | None = None) -> bool:
    """Whether we can read it. Hidden files and folders ``below`` a chosen one are not meant."""
    inside = path.relative_to(below) if below and path.is_relative_to(below) else path
    parts = inside.parts if below or not path.is_absolute() else (path.name,)
    hidden = any(part.startswith(".") for part in parts)
    return path.suffix.lower() in ACCEPTED and not hidden


def _by_name(path: PurePath) -> list[tuple[int, int, str]]:
    pieces = re.split(r"(\d+)", str(path).casefold())
    return [(1, int(p), "") if p.isdecimal() else (2, 0, p) for p in pieces if p]


def select(paths: Iterable[PurePath], below: PurePath | None = None) -> Selection:
    """Sort "Chapter 2" before "Chapter 10" and set aside what is not a book."""
    paths = list(paths)
    return Selection(
        files=tuple(sorted((p for p in paths if is_book_file(p, below)), key=_by_name)),
        ignored=tuple(p for p in paths if not is_book_file(p, below)),
    )


NO_BOOK = f"There is no book in there. Recitara reads {', '.join(ACCEPTED)}."
"""Said when nothing of what was chosen can be read."""


def ignored_line(names: Sequence[str]) -> str:
    """Say which files stay behind, by name as long as they are few."""
    if not names:
        return ""
    shown = join([*names[:3], "more"] if len(names) > 3 else names)
    return f"{count(len(names), 'other file')} cannot be read as a book: {shown}."
