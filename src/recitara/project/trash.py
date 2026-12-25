"""Letting go of books, and changing one's mind."""

import json
import re
from collections.abc import Iterator
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from pathlib import Path

from recitara.contract.errors import NotFoundError
from recitara.contract.projects import ProjectSummary
from recitara.contract.trash import Trash, TrashedBook
from recitara.files import DELETING, delete_folder, exclusive, size_of
from recitara.project import views
from recitara.project.folder import MANIFEST
from recitara.project.store import TRASH_STAMP
from recitara.project.workspace import Workspace

_NAME = re.compile(r"(?P<project>.+)-(?P<stamp>\d{8}-\d{6})(-\d+)?")


class Trashcan:
    """Use cases around the trash: a folder beside the projects that only the user empties.

    A book is moved there as it is. When it was, and what it was called, is in the name of its
    folder, so nothing has to be written into a project that may not even be readable.
    """

    def __init__(self, workspace: Workspace) -> None:
        self._store = workspace.store

    def discard(self, project_id: str) -> TrashedBook:
        """Move a project to the trash. Refused while a job works on it."""
        with self._alone():
            return _described(self._store.discard(project_id))

    def contents(self) -> Trash:
        """Return what is in the trash, the latest first."""
        books = sorted(map(_described, self._folders()), key=lambda b: b.discarded_at, reverse=True)
        # What could not be deleted completely still takes its space.
        remains = sum(size_of(folder) for folder in self._remains())
        return Trash(
            folder=str(self._store.trash_dir),
            size=remains + sum(book.size for book in books),
            books=tuple(books),
        )

    def get(self, entry: str) -> TrashedBook:
        """Describe one book in the trash."""
        return _described(self._require(entry))

    def restore(self, entry: str) -> ProjectSummary:
        """Put a book back, under its old id or, if that is taken by now, the next free one."""
        with self._alone():
            folder = self._require(entry)
            project_id = self._store.take_back(folder, _told_by_name(folder)[0])
        return views.summary(self._store.listed(project_id))

    def empty(self, entry: str | None = None) -> Trash:
        """Delete one book for good, or everything. Return what is left."""
        with self._alone():
            doomed = list(self._folders()) if entry is None else [self._require(entry)]
            for folder in (*doomed, *self._remains()):
                delete_folder(folder)
        return self.contents()

    def _folders(self) -> Iterator[Path]:
        folder = self._store.trash_dir
        found = sorted(folder.iterdir()) if folder.is_dir() else []
        return (path for path in found if path.is_dir() and not path.name.startswith("."))

    def _remains(self) -> list[Path]:
        return sorted(self._store.trash_dir.glob(f"{DELETING}*"))

    def _require(self, entry: str) -> Path:
        # Compared with what is there and never joined to a path, so it cannot lead elsewhere.
        found = next((folder for folder in self._folders() if folder.name == entry), None)
        if found is None:
            raise NotFoundError(f"There is no book “{entry}” in the trash.")
        return found

    def _alone(self) -> AbstractContextManager[None]:
        """Keep two from restoring and deleting the same book."""
        return exclusive(
            self._store.trash_dir / ".trash.lock",
            wait_s=20,
            busy="Somebody else is working on the trash. Please try again.",
        )


def _described(folder: Path) -> TrashedBook:
    project_id, discarded_at = _told_by_name(folder)
    title, author = _told_by_manifest(folder)
    return TrashedBook(
        entry=folder.name,
        project=project_id,
        title=title or project_id,
        author=author,
        discarded_at=discarded_at,
        size=size_of(folder),
        path=str(folder),
    )


def _told_by_name(folder: Path) -> tuple[str, datetime]:
    """Return the id and the time. A folder that somebody put there by hand has only a name."""
    if match := _NAME.fullmatch(folder.name):
        try:
            when = datetime.strptime(match["stamp"], TRASH_STAMP).replace(tzinfo=UTC)
        except ValueError:
            pass  # Digits, but no date.
        else:
            return match["project"], when
    return folder.name, datetime.fromtimestamp(folder.stat().st_mtime, UTC)


def _told_by_manifest(folder: Path) -> tuple[str, str]:
    """Return title and author if they can be read. The rest of the file may be damaged or old."""
    try:
        raw = json.loads((folder / MANIFEST).read_bytes())
        return str(raw.get("title") or ""), str(raw.get("author") or "")
    except (OSError, ValueError, AttributeError):
        return "", ""
