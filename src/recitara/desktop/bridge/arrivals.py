"""Making a book, from wherever it comes, and opening it."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtQml import QmlElement

from recitara.contract.projects import NewProject
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.qt import QmlUncreatable
from recitara.desktop.model.next_step import Section
from recitara.ports import RecitaraError

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The two ways to a new book are made of it.")
class ArrivalBridge(Bridge):
    """What a part of the page has in common with the other: in the end, there is a book."""

    def _pause(self, length: int, then: Callable[[], None]) -> QTimer:
        """Return a timer that does something once nobody has typed for a while."""
        timer = QTimer(self, singleShot=True, interval=length)
        timer.timeout.connect(then)
        return timer

    def _create(
        self,
        name: str,
        create: Callable[..., NewProject],
        refused: Callable[[str], None],
        added: Callable[[], None],
        *,
        reuse: bool = True,
    ) -> None:
        """Make a book, or find the one that was made of the same files before."""

        def failed(error: RecitaraError) -> None:
            refused(str(error))
            self.changed.emit()

        def done(new: NewProject) -> None:
            added()
            self.changed.emit()
            self._show(new, lambda: self._create(name, create, refused, added, reuse=False))

        self._do(name, lambda client: create(client, reuse=reuse), done, refused=failed)
        self.changed.emit()

    def _show(self, new: NewProject, again: Callable[[], None]) -> None:
        """Open a new book, unless somebody has gone on to something else meanwhile."""

        def open_it() -> None:
            self.hub.navigation.openBook(new.project.id, Section.TEXT)

        said = f"“{new.project.metadata.title}” is in your library"
        if self.hub.navigation.place.page != "new":
            self.hub.notices.tell(
                f"{said} {'already' if new.known else 'now'}.", "Open it", open_it
            )
            return
        if new.known:
            self.hub.notices.tell(f"{said} already.", "Add it once more", again)
        open_it()
