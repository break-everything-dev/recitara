"""Looks at files that somebody wants to have read, before the service gets to see them.

Runs in a worker: a folder may be large, or on a disk that has to wake up first.
"""

import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from recitara.desktop.model.files import NO_BOOK, select
from recitara.ports import RecitaraError

_MOST = 5000
"""More files than this in a folder: somebody has picked their whole library, or their disk."""
_LINE_BY_LINE = {".txt", ".text"}
_PLAIN = {*_LINE_BY_LINE, ".md"}


@dataclass(frozen=True)
class BookFile:
    """A file that will be read."""

    path: Path
    shown: str
    """Its name, with the folders inside of the one that was chosen."""
    size: int


@dataclass(frozen=True)
class Incoming:
    """What was chosen or dropped."""

    given: tuple[Path, ...]
    """What the service is asked to read. Folders as a whole: their names order the chapters."""
    files: tuple[BookFile, ...]
    ignored: tuple[str, ...]
    text: str
    """What the first file says, or nothing if only the service can read it."""

    @property
    def in_blocks(self) -> bool:
        """Whether an empty line has to come before a heading in the first file."""
        return self.files[0].path.suffix.lower() not in _LINE_BY_LINE


def look_into(paths: Iterable[Path]) -> Incoming:
    """Find the books among files and folders. Raises if there are none."""
    given: list[Path] = []
    files: list[BookFile] = []
    ignored: list[str] = []
    try:
        for path in paths:
            folder = path if path.is_dir() else None
            found = select(_inside(path) if folder else [path], folder)
            files += [_described(Path(file), path.parent) for file in found.files]
            ignored += [_shown(Path(file), path.parent) for file in found.ignored]
            if found.files:
                given.append(path)
        if not files:
            raise RecitaraError(NO_BOOK)
        return Incoming(tuple(given), tuple(files), tuple(ignored), _text(files[0].path))
    except OSError as error:
        reason = error.strerror or type(error).__name__
        raise RecitaraError(f"These files could not be opened: {reason}.") from error


def _inside(folder: Path) -> list[Path]:
    """Return every file below a folder, except what is hidden: nobody means that."""
    found: list[Path] = []
    for place, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if not name.startswith(".")]
        found += [Path(place, name) for name in names if not name.startswith(".")]
        if len(found) > _MOST:
            raise RecitaraError(
                f"There are more than {_MOST:,} files in “{folder.name}”. Choose the folder of "
                "one book."
            )
    return found


def _described(path: Path, above: Path) -> BookFile:
    return BookFile(path=path, shown=_shown(path, above), size=path.stat().st_size)


def _shown(path: Path, above: Path) -> str:
    return path.relative_to(above).as_posix()


def _text(path: Path) -> str:
    """Read plain text. Old files are often not in UTF-8; for a preview a guess will do."""
    if path.suffix.lower() not in _PLAIN:
        return ""
    content = path.read_bytes()
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")
