"""The shelf. Also the example of how a page is built: see ``docs/window.md``."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.events import News
from recitara.contract.projects import ProjectSummary
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.books import binding_of
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.cast_list import simplify
from recitara.desktop.model.job_progress import describe_job, progress_line
from recitara.desktop.model.next_step import next_step, section_of_work

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_MANY = 12
"""From this many books on, a search field is quicker than looking."""
_FIELDS = (
    "book", "title", "author", "binding", "cover", "problem",
    "status", "action", "section", "progress",
    "working", "share", "unsized", "timeLeft",
)  # fmt: skip


@QmlElement
@QmlUncreatable("The window has one.")
class LibraryBridge(Bridge):
    """All books, the one touched last first."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._query = ""
        self._covers: dict[str, tuple[object, str]] = {}
        self._others = Rows(_FIELDS, key="book", parent=self)
        self._books: Document[list[ProjectSummary]] = Document(
            hub.link, "books", lambda client: client.projects(), self
        )
        self._needs(self._books)
        hub.link.news.connect(self._hear)
        hub.jobs.changed.connect(self._update)
        hub.jobs.tick.connect(self._update)

    def _hear(self, news: News) -> None:
        if news.complete or news.projects:
            self._books.refresh()

    def _update(self) -> None:
        books = self._books.value or []
        for book in books:
            self._fetch_cover(book)
        words = simplify(self._query).split()
        current = self._current()
        self._others.show(
            [
                self._row(book)
                for book in books
                if book is not current
                and all(word in simplify(f"{book.title} {book.author}") for word in words)
            ]
        )
        super()._update()

    def title_of(self, book: str) -> str:
        """Return the title of a book, or its id while we do not know it."""
        return next((b.title for b in self._books.value or [] if b.id == book), book)

    def section_of(self, book: str) -> str:
        """Return where to open a book, or nothing if there is no such book."""
        found = next((b for b in self._books.value or [] if b.id == book and not b.problem), None)
        if found is None:
            return ""
        job = self.hub.jobs.latest(book)
        if job and not job.finished:
            return section_of_work(job).value
        return next_step(found).section.value

    # ---- what the page shows ----

    @Property(QObject, constant=True)
    def others(self) -> QObject:
        """Every book but the current one, or those that match the search."""
        return self._others

    @Property("QVariantMap", notify=changed)
    def current(self) -> dict[str, Any]:
        """The book touched last, with the one thing to do next; empty without one."""
        book = self._current()
        return self._row(book) if book else {}

    @Property(int, notify=changed)
    def count(self) -> int:
        """How many books there are."""
        return len(self._books.value or [])

    @Property(bool, notify=changed)
    def searchable(self) -> bool:
        """Whether there are enough books to search among them."""
        return self.count > _MANY

    @Property(str, notify=changed)
    def query(self) -> str:
        """What is being searched for."""
        return self._query

    def _current(self) -> ProjectSummary | None:
        if self._query:  # A search looks at all books alike.
            return None
        return next((book for book in self._books.value or [] if not book.problem), None)

    def _row(self, book: ProjectSummary) -> dict[str, Any]:
        step = next_step(book)
        job = self.hub.jobs.latest(book.id)
        working = job if job and not job.finished else None
        return {
            "book": book.id,
            "title": book.title,
            "author": book.author,
            "binding": binding_of(book.title),
            "cover": self._covers.get(book.id, (None, ""))[1],
            "problem": book.problem,
            "status": describe_job(working) if working else step.status,
            "action": "Show the progress" if working else step.action,
            "section": (section_of_work(working) if working else step.section).value,
            "progress": step.progress,
            "working": working is not None,
            "share": working.share if working else 0.0,
            "unsized": working is not None and working.total == 0,
            "timeLeft": progress_line(working, now()) if working else "",
        }

    def _fetch_cover(self, book: ProjectSummary) -> None:
        """Find out where the picture of a book is, again whenever the book has changed."""
        if not book.has_cover or self._covers.get(book.id, (None,))[0] == book.updated_at:
            return
        before = self._covers.get(book.id, (None, ""))[1]
        self._covers[book.id] = (book.updated_at, before)

        def show(address: str) -> None:
            self._covers[book.id] = (book.updated_at, address)
            self._update()

        self.hub.link.ask(
            lambda client: _picture(client.cover(book.id).path, book.updated_at), show
        )

    # ---- what the user can do ----

    @Slot(str)
    def search(self, query: str) -> None:
        """Show only books whose title or author has these words."""
        self._query = query.strip()
        self._update()

    @Slot(str, str)
    def trash(self, book: str, title: str) -> None:
        """Let go of a book. The page has asked before."""
        self._books.change(
            lambda client, _: client.discard_project(book),
            expect=lambda books: [b for b in books if b.id != book],
            settle=lambda books, _: [b for b in books if b.id != book],
            refused=self.hub.notices.problem,
            settled=lambda _: self.hub.notices.tell(f"“{title}” is in the trash folder."),
        )
        self.hub.navigation.forget(book)

    @Slot(str)
    def openFolder(self, book: str) -> None:  # noqa: N802
        """Show the finished files of a book in the file manager."""

        def show(folder: str) -> None:
            from PySide6.QtGui import QDesktopServices

            if not Path(folder).is_dir():
                self.hub.notices.tell("There are no finished files of this book yet.")
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(folder)):
                self.hub.notices.problem(f"The folder could not be shown. It is {folder}")

        self._do("folder", lambda client: client.project(book).output_folder, show)


def _picture(path: str, version: object) -> str:
    """Return the address of a picture. A new version has a new one, so that Qt reads it anew."""
    address = QUrl.fromLocalFile(path)
    address.setFragment(str(version))
    return address.toString()
