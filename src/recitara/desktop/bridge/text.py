"""The page about what is read and what is left out."""

from PySide6.QtCore import QObject, Signal
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import QmlUncreatable

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class TextBridge(Bridge):
    """The page about what is read and what is left out."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._needs(book.project, book.chapters)
