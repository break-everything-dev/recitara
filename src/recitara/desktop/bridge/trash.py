"""The trash: books that were let go, and the two ways out of it."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.events import News
from recitara.contract.trash import Trash, TrashedBook
from recitara.contract.wording.format import size
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import trash as says

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The library has one.")
class TrashBridge(Bridge):
    """Books come in from the shelf. They leave it again, or are deleted, and never by themselves.

    ``returned`` is called when a book is back among the others.
    """

    changed = Signal()

    def __init__(
        self, hub: Hub, returned: Callable[[], None], parent: QObject | None = None
    ) -> None:
        super().__init__(hub, parent)
        self._returned = returned
        self._books = Rows(("entry", "title", "author", "about"), key="entry", parent=self)
        self._trash: Document[Trash] = Document(
            hub.link, "trash", lambda client: client.trash(), self
        )
        self._needs(self._trash)
        hub.link.news.connect(self._hear)

    def _hear(self, news: News) -> None:
        # Somebody else may have let go of a book. Changes to one that stays are none of ours.
        if news.complete or None in news.projects.values():
            self._trash.refresh()

    def _update(self) -> None:
        self._books.show([_row(book) for book in self._value.books] if self._trash.value else [])
        super()._update()

    @property
    def _value(self) -> Trash:
        return self._trash.value or Trash(folder="", size=0, books=())

    def _book(self, entry: str) -> TrashedBook | None:
        return next((book for book in self._value.books if book.entry == entry), None)

    # ---- what the page shows ----

    @Property(QObject, constant=True)
    def books(self) -> QObject:
        """What is in it, the latest first: ``entry``, ``title``, ``author``, ``about``."""
        return self._books

    @Property(str, notify=changed)
    def label(self) -> str:
        """What the way to it says; nothing while there is nothing in it."""
        return says.label(self._trash.value)

    @Property(bool, notify=changed)
    def empty(self) -> bool:
        """Whether there is nothing to delete."""
        return not self._value.size

    @Property(str, notify=changed)
    def about(self) -> str:
        """What this trash is, and how much is in it."""
        return says.about(self._value)

    @Property(str, notify=changed)
    def beforeEmptying(self) -> str:  # noqa: N802
        """What emptying it means, for the question before."""
        return says.before_emptying(self._value)

    @Slot(str, result=str)
    def beforeTrashing(self, title: str) -> str:  # noqa: N802
        """Return what letting go of a book means, for the question before."""
        return says.before_trashing(title, self._trash.value)

    @Slot(str, result=str)
    def beforeDeleting(self, entry: str) -> str:  # noqa: N802
        """Return what deleting one book means, for the question before."""
        book = self._book(entry)
        return says.before_deleting(book) if book else ""

    # ---- what the user can do ----

    @Slot()
    def look(self) -> None:
        """Read it afresh: a command elsewhere may have emptied it."""
        self._trash.refresh()

    def receive(self, book: TrashedBook) -> None:
        """Say that a book is here now, and offer to take it back."""
        self._trash.refresh()
        self.hub.notices.tell(
            f"“{book.title}” is in the trash.", "Take it back", lambda: self.takeBack(book.entry)
        )

    @Slot(str)
    def takeBack(self, entry: str) -> None:  # noqa: N802
        """Put a book back on the shelf, as it was."""

        def settled(title: str) -> None:
            self.hub.notices.tell(f"“{title}” is back on the shelf.")
            self._returned()

        self._trash.change(
            lambda client, _: client.restore_project(entry),
            expect=lambda trash: says.without(trash, entry),
            settle=lambda trash, _: says.without(trash, entry),
            refused=self.hub.notices.problem,
            settled=lambda book: settled(book.title),
        )

    @Slot(str)
    def delete(self, entry: str) -> None:
        """Delete one book for good. The page has asked before."""
        book = self._book(entry)
        if book:
            freed = f"“{book.title}” is deleted. {size(book.size)} are free again."
            self._delete(entry, lambda trash: says.without(trash, entry), freed)

    @Slot()
    def clear(self) -> None:
        """Delete everything for good. The page has asked before."""
        freed = f"The trash is empty. {size(self._value.size)} are free again."
        self._delete(None, says.emptied, freed)

    def _delete(self, entry: str | None, expect: Callable[[Trash], Trash], said: str) -> None:
        self._trash.change(
            lambda client, _: client.empty_trash(entry),
            expect=expect,
            settle=lambda _, left: left,
            refused=self.hub.notices.problem,
            settled=lambda _: self.hub.notices.tell(said),
        )


def _row(book: TrashedBook) -> dict[str, Any]:
    return {
        "entry": book.entry,
        "title": book.title,
        "author": book.author,
        "about": says.describe(book),
    }
