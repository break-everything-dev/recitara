"""Hands a cast on to the next book of a series, or takes over an earlier one."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QStandardPaths, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtQml import QmlElement

from recitara.contract.casts import MergeReport
from recitara.contract.projects import LocalFile, ProjectSummary
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.books import binding_of
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.cast_words import merge_headline, merge_line
from recitara.ports import RecitaraError

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_ENDING = ".cast.zip"


@QmlElement
@QmlUncreatable("The cast page has one.")
class CastTransferBridge(Bridge):
    """The books that have a cast to give, and what became of taking one."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._book = book
        self._report: MergeReport | None = None
        self._failure = ""
        self._books: Document[list[ProjectSummary]] = Document(
            hub.link, "books with a cast", lambda client: client.projects(), self
        )

    @Slot()
    def begin(self) -> None:
        """Start afresh: the dialog opens."""
        self._report, self._failure = None, ""
        self._books.refresh()
        self._needs(self._books)
        self._update()

    # ---- where voices can come from ----

    @Property("QVariantList", notify=changed)
    def sources(self) -> list[dict[str, Any]]:
        """The other books in the library that have been read."""
        return [
            {
                "book": book.id,
                "title": book.title,
                "author": book.author,
                "binding": binding_of(book.title),
            }
            for book in self._books.value or []
            if book.id != self._book.id and not book.problem and book.stages.analysed.done
        ]

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why nothing could be taken from what was chosen last."""
        return self._failure

    @Slot(str)
    def bringFrom(self, other: str) -> None:  # noqa: N802
        """Take the voices of another book in the library."""
        self._bring(lambda client: client.import_cast_from(self._book.id, other))

    @Slot(str)
    def bringFile(self, address: str) -> None:  # noqa: N802
        """Take the voices from a file."""
        path = QUrl(address).toLocalFile()
        self._bring(lambda client: client.import_cast(self._book.id, path))

    def _bring(self, work: Any) -> None:
        if self.busy:
            return
        self._set_busy("bring")
        self._failure = ""
        self._update()

        def done(report: MergeReport) -> None:
            self._report = report
            self._set_busy("")
            self._book.refresh()
            self._update()

        def refused(error: RecitaraError) -> None:
            self._failure = str(error)
            self._set_busy("")
            self._update()

        self.hub.link.ask(work, done, refused)

    # ---- what became of it ----

    @Property(bool, notify=changed)
    def done(self) -> bool:
        """Whether voices have been taken over."""
        return self._report is not None

    @Property(str, notify=changed)
    def headline(self) -> str:
        """How many."""
        return merge_headline(self._report) if self._report else ""

    @Property("QVariantList", notify=changed)
    def entries(self) -> list[dict[str, str]]:
        """What happened to everybody."""
        entries = self._report.entries if self._report else ()
        return [{"name": entry.name, "words": merge_line(entry)} for entry in entries]

    # ---- handing it on ----

    @Property(QUrl, constant=True)
    def folder(self) -> QUrl:
        """Where to save the cast, unless the user knows better."""
        return QUrl.fromLocalFile(_documents())

    @Property(QUrl, constant=True)
    def suggested(self) -> QUrl:
        """The file there, called like the book."""
        project = self._book.project.value
        title = project.metadata.title if project else self._book.id
        name = "".join(" " if letter in '<>:"/\\|?*' else letter for letter in title).strip()
        return QUrl.fromLocalFile(str(Path(_documents()) / f"{name}{_ENDING}"))

    @Slot(str)
    def save(self, address: str) -> None:
        """Write the cast to a file for another book."""
        path = QUrl(address).toLocalFile()
        if not path.endswith((".zip", ".json")):
            path += _ENDING

        def tell(file: LocalFile) -> None:
            saved = Path(file.path)

            def show_folder() -> None:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(saved.parent)))

            self.hub.notices.tell(
                f"The cast is saved as {saved.name}.", "Show the folder", show_folder
            )

        self._do("save", lambda client: client.export_cast(self._book.id, path), tell)


def _documents() -> str:
    return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
