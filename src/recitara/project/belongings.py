"""Everything Recitara keeps on a computer, by name, so that it can be taken away again.

Only what is listed here is ever deleted: somebody may have pointed ``RECITARA_HOME`` at a folder
that holds other things as well.
"""

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_cache_path, user_data_path

from recitara.paths import home_dir


@dataclass(frozen=True, slots=True)
class Belonging:
    """A file or folder of ours."""

    path: Path
    what: str
    """What a person would call it."""

    def size(self) -> int:
        """Return how many bytes deleting it would free."""
        if not self.path.is_dir() or self.path.is_symlink():
            return self.path.lstat().st_size if self.path.exists() else 0
        inside = (file for file in self.path.rglob("*") if not file.is_symlink())
        return sum(file.stat().st_size for file in inside if file.is_file())

    def delete(self) -> None:
        """Delete it. Of a link only the link, never what it leads to."""
        if self.path.is_dir() and not self.path.is_symlink():
            shutil.rmtree(self.path)
        else:
            self.path.unlink(missing_ok=True)


_BOOKS = {
    "projects": "your books, with casts, recordings and finished audio",
    "trash": "books you threw away",
}
_REST = {
    "models": "voices and the listening model",
    "engines": "engines with an environment of their own",
    "sounds": "downloaded sounds",
    "catalogue": "the catalogue of Project Gutenberg",
    "relay": "questions and answers of a reading by hand",
    "logs": "logs",
    "cache": "files the window made to start faster",
    "config.json": "your defaults",
    "window.json": "the settings of the window",
    "jobs.json": "the list of what was done",
    "service.json": "the address of the background service",
    ".service.lock": "",
    ".jobs.lock": "",
    ".window.lock": "",
    ".config.lock": "",
}


def books() -> list[Belonging]:
    """Return what the user made: it goes only if they say so."""
    return _those(_BOOKS)


def everything_else() -> list[Belonging]:
    """Return what Recitara downloaded or wrote for itself, and can get or write again."""
    return [*_those(_REST), *_window_cache()]


def window_cache() -> Path:
    """Return where Qt keeps what it has made of the window, in the place it has for such things."""
    if sys.platform == "win32":
        return user_data_path("recitara") / "cache"
    return user_cache_path() / "Recitara"


def _window_cache() -> list[Belonging]:
    cache = window_cache()
    # On Windows it is in the data folder, unless that was moved, and so listed already.
    known = not cache.exists() or cache == home_dir() / "cache"
    return [] if known else [Belonging(cache, "files the window made to start faster")]


def _those(named: dict[str, str]) -> list[Belonging]:
    home = home_dir()
    found = (Belonging(home / name, what) for name, what in named.items())
    return [one for one in found if one.path.exists() or one.path.is_symlink()]
