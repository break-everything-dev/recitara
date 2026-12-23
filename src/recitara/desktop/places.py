"""Where somebody stopped listening, book by book.

Kept beside the settings of the window: it says something about whoever listens on this computer,
and nothing about the book.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path

from pydantic import AwareDatetime, Field, ValidationError

from recitara.domain.base import Model

log = logging.getLogger(__name__)

_MOST = 200
"""So many books are remembered, those heard last."""


class Heard(Model):
    """A place in a recording."""

    chapter: int = Field(ge=0)
    seconds: float = Field(ge=0)
    at: AwareDatetime


class _Places(Model):
    books: dict[str, Heard] = Field(default_factory=dict)


class PlaceStore:
    """Reads and writes ``listening.json``. Without it, or if it is damaged, books begin anew."""

    def __init__(self, folder: Path) -> None:
        self._path = folder / "listening.json"
        self._books = self._read()

    def _read(self) -> dict[str, Heard]:
        try:
            return _Places.model_validate_json(self._path.read_bytes()).books
        except FileNotFoundError:
            return {}
        except (OSError, ValidationError):
            log.warning("where somebody stopped listening could not be read")
            return {}

    def of(self, book: str) -> Heard | None:
        """Return where somebody stopped in a book."""
        return self._books.get(book)

    def remember(self, book: str, chapter: int, seconds: float) -> None:
        """Note a place."""
        self._books[book] = Heard(chapter=chapter, seconds=max(0, seconds), at=datetime.now(UTC))
        newest = sorted(self._books.items(), key=lambda item: item[1].at)[-_MOST:]
        self._books = dict(newest)
        self._write()

    def forget(self, book: str) -> None:
        """Begin anew next time: it was heard to the end."""
        if self._books.pop(book, None):
            self._write()

    def _write(self) -> None:
        draft = self._path.with_name(f".{self._path.name}.new")
        try:
            draft.write_text(_Places(books=self._books).model_dump_json(indent=2), "utf-8")
            draft.replace(self._path)
        except OSError as error:
            log.warning("where somebody stopped listening could not be saved: %s", error)
