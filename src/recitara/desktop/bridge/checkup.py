"""The page that says whether everything is in place, as ``recitara doctor`` does."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.checkup import Finding
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import checkup as says

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = ("part", "name", "condition", "detail", "way", "group", "notAsked")


@QmlElement
@QmlUncreatable("The settings have one.")
class CheckupBridge(Bridge):
    """Looks afresh whenever the page is opened. Nobody on the internet is asked before a click."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._rows = Rows(_FIELDS, key="part", parent=self)
        self._findings: Document[list[Finding]] = Document(
            hub.link, "checkup", lambda client: client.checkup(), self
        )
        self._needs(self._findings)

    def _update(self) -> None:
        self._rows.show(says.rows(self._findings.value or []))
        super()._update()

    @Property(QObject, constant=True)
    def rows(self) -> QObject:
        """Every part: ``name``, ``condition``, ``detail``, ``way`` to a ``group``, ``notAsked``."""
        return self._rows

    @Property(str, notify=changed)
    def verdict(self) -> str:
        """What came of it."""
        return says.verdict(self._findings.value or [])

    @Slot()
    def look(self) -> None:
        """Look again."""
        self._do("look", lambda client: client.checkup(), self._findings.put)

    @Slot()
    def ask(self) -> None:
        """Look again, and contact the language model on the internet as well."""
        self._do("ask", lambda client: client.checkup(ask=True), self._findings.put)
