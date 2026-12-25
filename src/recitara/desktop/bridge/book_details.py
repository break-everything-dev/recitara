"""Title, author and cover: what will be written into the audio files."""

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.projects import ProjectDetail
from recitara.contract.requests import ProjectPatch
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.domain.book import BookMetadata

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

FIELDS = {
    "title": "Title",
    "author": "Author",
    "translator": "Translator",
    "year": "Year",
    "series": "Series",
    "series_index": "Number in the series",
}
PICTURES = {".jpg", ".jpeg", ".png"}


@QmlElement
@QmlUncreatable("The bridge of the text has it.")
class BookDetailsBridge(Bridge):
    """What can be said about the book. Nothing changes before ``save``."""

    changed = Signal()
    saved = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._book = book
        self._cover = ""
        self._cover_for: object = None
        self._needs(book.project)

    @property
    def _metadata(self) -> BookMetadata | None:
        return self._book.project.value.metadata if self._book.project.value else None

    @Property("QVariantList", notify=changed)
    def fields(self) -> list[dict[str, str]]:
        """What there is to fill in: ``name``, ``label``, and what is there now."""
        known = self._metadata
        return [
            {"name": name, "label": label, "value": getattr(known, name) if known else ""}
            for name, label in FIELDS.items()
        ]

    @Property(str, notify=changed)
    def cover(self) -> str:
        """The address of the cover picture; empty if the book has none."""
        return self._cover

    @Slot()
    def open(self) -> None:
        """Fetch the picture that is there now, for the dialog."""
        project = self._book.project.value
        if project is None or not project.has_cover or self._cover_for == project.updated_at:
            return
        version = project.updated_at
        self._cover_for = version

        def show(address: str) -> None:
            self._cover = address
            self.changed.emit()

        def picture(path: str) -> str:
            address = QUrl.fromLocalFile(path)
            address.setFragment(str(version))  # Another version is read anew.
            return address.toString()

        self.hub.link.ask(lambda client: picture(client.cover(self._book.id).path), show)

    @Slot(QUrl, result=bool)
    def isPicture(self, file: QUrl) -> bool:  # noqa: N802
        """Whether a file could be a cover."""
        return file.isLocalFile() and Path(file.toLocalFile()).suffix.lower() in PICTURES

    @Slot("QVariantMap", QUrl)
    def save(self, values: dict[str, str], cover: QUrl) -> None:
        """Take over the fields by their names, and a new cover unless its address is empty."""
        known = self._metadata
        if known is None or not values.get("title", "").strip():
            return
        said = {name: str(values.get(name, "")).strip() for name in FIELDS}
        patch = ProjectPatch(metadata=known.model_copy(update=said))
        picture, book = cover.toLocalFile() if cover.isLocalFile() else "", self._book.id

        def done(project: ProjectDetail) -> None:
            self._book.project.put(project)
            self.saved.emit()

        def work(client):  # type: ignore[no-untyped-def]
            if picture:
                client.set_cover(book, picture)
            return client.update_project(book, patch)

        self._do("save", work, done, said="Details saved.")
