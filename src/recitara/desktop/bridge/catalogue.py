"""Finding a book in Project Gutenberg."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.downloads import CATALOGUE, Download
from recitara.contract.projects import NewProject
from recitara.contract.services import CatalogueEntry
from recitara.desktop.bridge.arrivals import ArrivalBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.internet import about_searching
from recitara.internet import said_by_variable
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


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
        self._likes(hub.services.downloads)
        self._update()

    @Property(str, notify=changed)
    def query(self) -> str:
        """What is being searched for."""
        return self._query

    @Property(bool, notify=changed)
    def fetchesFirst(self) -> bool:  # noqa: N802
        """Whether the first search has to fetch the catalogue, because it is not here yet."""
        return self._is_missing and not self._is_offline

    @property
    def _is_missing(self) -> bool:
        catalogue = self._catalogue
        return catalogue is not None and not catalogue.here

    @Property(str, notify=changed)
    def announcement(self) -> str:
        """What a search fetches from the internet, and what it does not send, said beforehand."""
        return about_searching(self._catalogue, offline=self._is_offline)

    @property
    def _catalogue(self) -> Download | None:
        known = self.hub.services.downloads.value or []
        return next((item for item in known if item.id == CATALOGUE), None)

    @property
    def _is_offline(self) -> bool:
        config = self.hub.services.config.value
        said = said_by_variable()
        return said if said is not None else config is not None and config.offline

    @Slot(str)
    def write(self, query: str) -> None:
        """Take note of what is typed. Nobody is asked before ``search``."""
        self._query = query.strip()
        self._search_problem = self._failure = ""
        if not self._query:
            self._searching = False
            self._answered = ""
            self._results.show([])
        self.changed.emit()

    @Property(bool, notify=changed)
    def canSearch(self) -> bool:  # noqa: N802
        """Whether there is anything to look for, and something to look for it in."""
        return len(self._query) >= 2 and not (self._is_missing and self._is_offline)

    @Slot()
    def search(self) -> None:
        """Look for what has been typed, because somebody pressed Enter or the button."""
        if self.canSearch and not self._searching:
            self._search()

    @Slot()
    def searchAgain(self) -> None:  # noqa: N802
        """Try again after something went wrong."""
        self._search()

    def _search(self) -> None:
        words = self._query
        self._searching, self._search_problem = True, ""
        self.changed.emit()

        def found(books: list[CatalogueEntry]) -> None:
            self._searching, self._answered = False, words
            self.hub.services.downloads.refresh_if_wanted()  # The catalogue is here by now.
            self._results.show(
                [{"number": b.id, "title": b.title, "author": b.author} for b in books]
            )
            self.changed.emit()

        def refused(error: RecitaraError) -> None:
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
