"""The page where books come in."""

from PySide6.QtCore import QObject, Signal
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import QmlUncreatable

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The window has one.")
class NewBookBridge(Bridge):
    """The page where books come in."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._update()
