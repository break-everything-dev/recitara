"""How names and rare words of a book are said."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The bridge of the script has it.")
class PronunciationsBridge(Bridge):
    """The list of words that are written one way and said another."""

    changed = Signal()
    added = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._book = book

    @Slot()
    def open(self) -> None:
        """Fetch the list. Nobody needs it before."""
        self._needs(self._book.pronunciations)

    @Property("QVariantList", notify=changed)
    def entries(self) -> list[dict[str, str]]:
        """Every entry, as ``written`` and ``spoken``."""
        known = self._book.pronunciations.value or {}
        return [{"written": written, "spoken": spoken} for written, spoken in known.items()]

    @Slot(str, str)
    def add(self, written: str, spoken: str) -> None:
        """Have a word said in a certain way."""
        known = dict(self._book.pronunciations.value or {})
        known[written.strip()] = spoken.strip()
        self._save(known, new=True)

    @Slot(str)
    def forget(self, written: str) -> None:
        """Have a word said as it is written again."""
        known = self._book.pronunciations.value or {}
        self._save({w: s for w, s in known.items() if w != written}, new=False)

    def _save(self, entries: dict[str, str], *, new: bool) -> None:
        self._set_busy("add" if new else "")

        def settled(_: dict[str, str]) -> None:
            self._set_busy("")
            if new:
                self.added.emit()

        def refused(problem: str) -> None:
            self._set_busy("")
            self.hub.notices.problem(problem)

        self._book.pronunciations.change(
            lambda client, _: client.set_pronunciations(self._book.id, entries),
            expect=lambda _: entries,
            settle=lambda _, answer: answer,
            settled=settled,
            refused=refused,
        )
