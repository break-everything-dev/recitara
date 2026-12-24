"""What the bridges of all pages have in common. ``docs/window.md`` shows how to write one."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

A = TypeVar("A")


@QmlElement
@QmlUncreatable("Every page has its own.")
class Bridge(QObject):
    """One page's view of the service.

    A subclass names the documents it needs with ``_needs``, turns them into properties, and
    offers slots for what the user can do. It declares a signal ``changed`` of its own and uses
    it as the ``notify`` of all its properties; that is emitted whenever a document changes.
    (Qt for Python crashes if ``notify`` names a signal of a base class.)
    """

    changed: Signal
    status_changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.hub = hub
        self._documents: list[Document[Any]] = []
        self._optional: list[Document[Any]] = []
        self._busy = ""

    # ---- data ----

    def _needs(self, *documents: Document[Any]) -> None:
        """Fetch these, and call the page ready once all of them are there."""
        self._watch(documents, self._documents)

    def _likes(self, *documents: Document[Any]) -> None:
        """Fetch these, too, but do not wait for them: not every book has a cast."""
        self._watch(documents, self._optional)

    def _watch(self, documents: tuple[Document[Any], ...], into: list[Document[Any]]) -> None:
        for document in documents:
            if document not in into:
                into.append(document)
                document.changed.connect(self._update)
                document.want()
        self._update()

    def _drop(self, *documents: Document[Any]) -> None:
        """Stop watching documents, for instance those of the chapter that was open."""
        for document in documents:
            for watched in (self._documents, self._optional):
                if document in watched:
                    watched.remove(document)
                    document.changed.disconnect(self._update)

    def _update(self) -> None:
        self.changed.emit()
        self.status_changed.emit()

    @Property(bool, notify=status_changed)
    def ready(self) -> bool:
        """Whether everything the page needs is there."""
        return all(document.value is not None for document in self._documents)

    @Property(str, notify=status_changed)
    def problem(self) -> str:
        """Why something could not be fetched, while there is nothing older to show."""
        missing = (d.problem for d in self._documents if d.value is None and d.problem)
        return str(next(missing, ""))

    @Slot()
    def reload(self) -> None:
        """Try again to fetch what is missing."""
        for document in (*self._documents, *self._optional):
            document.refresh()

    # ---- doing things ----

    @Property(str, notify=status_changed)
    def busy(self) -> str:
        """The name of what the user has just started and we have no answer to; or nothing."""
        return self._busy

    def _do(
        self,
        name: str,
        work: Callable[[Client], A],
        then: Callable[[A], None] | None = None,
        *,
        said: str = "",
        refused: Callable[[RecitaraError], None] | None = None,
    ) -> None:
        """Ask for something once, with a button that shows ``name`` as busy meanwhile.

        ``said`` confirms it afterwards. If it is refused, the user reads why: in a message, or
        wherever ``refused`` puts it.
        """
        if self._busy == name:
            return
        self._set_busy(name)

        def done(answer: A) -> None:
            self._set_busy("")
            if said:
                self.hub.notices.tell(said)
            if then:
                then(answer)

        def failed(error: RecitaraError) -> None:
            self._set_busy("")
            (refused or self.hub.notices.problem)(error)

        self.hub.link.ask(work, done, failed)

    def _start(
        self,
        name: str,
        work: Callable[[Client], Job],
        *,
        said: str = "",
        refused: Callable[[RecitaraError], None] | None = None,
    ) -> None:
        """Set work going. Its job shows at once, before the news brings it."""
        self._do(name, work, self.hub.jobs.remember, said=said, refused=refused)

    def _set_busy(self, name: str) -> None:
        self._busy = name
        self.status_changed.emit()
