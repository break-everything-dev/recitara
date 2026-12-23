"""Finding a book in Project Gutenberg."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.projects import NewProject
from recitara.contract.services import CatalogueEntry
from recitara.desktop.bridge.arrivals import ArrivalBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_PAUSE_MS = 400
"""How long somebody has to stop typing, so that one search is sent and not ten."""


@QmlElement
@QmlUncreatable("The page where books come in has one.")
class CatalogueBridge(ArrivalBridge):
    """A search, what it found, and fetching one of those books."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._query = ""
        self._answered = ""
        """The words the results belong to."""
        self._searching = False
        self._search_problem = ""
        self._adding = 0
        self._failure = ""
        self._results = Rows(("number", "title", "author"), key="number", parent=self)
        self._typing = self._pause(_PAUSE_MS, self._search)
        self._update()

    @Property(str, notify=changed)
    def query(self) -> str:
        """What is being searched for."""
        return self._query

    @Slot(str)
    def search(self, query: str) -> None:
        """Look for a title or an author, as soon as nobody is typing any more."""
        self._query = query.strip()
        self._search_problem = self._failure = ""
        self._typing.start()
        if len(self._query) < 2:
            self._typing.stop()
            self._searching = False
            self._answered = ""
            self._results.show([])
        self.changed.emit()

    @Slot()
    def searchAgain(self) -> None:  # noqa: N802
        """Try again after something went wrong."""
        self._search()

    def _search(self) -> None:
        words = self._query
        self._searching, self._search_problem = True, ""
        self.changed.emit()

        def found(books: list[CatalogueEntry]) -> None:
            if words != self._query:
                return  # Somebody has typed on, and another answer is on its way.
            self._searching, self._answered = False, words
            self._results.show(
                [{"number": b.id, "title": b.title, "author": b.author} for b in books]
            )
            self.changed.emit()

        def refused(error: RecitaraError) -> None:
            if words == self._query:
                self._searching, self._search_problem = False, str(error)
                self.changed.emit()

        self.hub.link.ask(lambda client: client.search_gutenberg(words), found, refused)

    @Property(bool, notify=changed)
    def searching(self) -> bool:
        """Whether an answer is on its way."""
        return self._searching

    @Property(str, notify=changed)
    def searchProblem(self) -> str:  # noqa: N802
        """Why the catalogue could not be searched."""
        return self._search_problem

    @Property(QObject, constant=True)
    def results(self) -> QObject:
        """The books found: ``number``, ``title``, ``author``."""
        return self._results

    @Property(str, notify=changed)
    def nothingFound(self) -> str:  # noqa: N802
        """What to say if there is no such book."""
        if self._searching or not self._answered or self._results.rows:
            return ""
        return f"Nothing found for “{self._answered}”. Try fewer words."

    @Property(int, notify=changed)
    def adding(self) -> int:
        """The number of the book that is being fetched, or 0."""
        return self._adding

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why a book could not be fetched."""
        return self._failure

    @Slot(int)
    def add(self, book: int) -> None:
        """Fetch a book and open it."""

        def create(client: Client, *, reuse: bool) -> NewProject:
            return client.create_project_from_gutenberg(book, reuse=reuse)

        def refused(reason: str) -> None:
            self._adding, self._failure = 0, reason

        def added() -> None:
            self._adding = 0

        if not self.busy:
            self._adding, self._failure = book, ""
            self._create("fetch", create, refused, added)
