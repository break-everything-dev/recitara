"""The page where books come in: from this computer, or from Project Gutenberg."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.projects import IngestOptions, NewProject
from recitara.contract.wording.format import number, size
from recitara.desktop.bridge.arrivals import ArrivalBridge
from recitara.desktop.bridge.catalogue import CatalogueBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.incoming import Incoming, look_into
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.chapter_pattern import (
    PatternPreview,
    describe_preview,
    preview_pattern,
)
from recitara.desktop.model.files import ACCEPTED, ignored_line
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_PATTERN_PAUSE_MS = 150
_SHOWN_HEADINGS = 200


@QmlElement
@QmlUncreatable("The window has one.")
class NewBookBridge(ArrivalBridge):
    """What somebody has chosen so far stays when they look at another page meanwhile."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._incoming: Incoming | None = None
        self._looking = False
        self._options = IngestOptions()
        self._preview = PatternPreview()
        self._failure = ""
        self._files = Rows(("name", "size"), key="name", parent=self)
        self._headings = Rows(("line", "text"), key="line", parent=self)
        self._pattern_pause = self._pause(_PATTERN_PAUSE_MS, self._try_pattern)
        self._catalogue = CatalogueBridge(hub, self)
        self._update()

    @Property(CatalogueBridge, constant=True)
    def catalogue(self) -> QObject:
        """The way through Project Gutenberg."""
        return self._catalogue

    # ---- files ----

    @Property("QStringList", constant=True)
    def filters(self) -> list[str]:
        """What a file dialog offers."""
        return [f"Books ({' '.join(f'*{ending}' for ending in ACCEPTED)})", "All files (*)"]

    @Property(bool, notify=changed)
    def looking(self) -> bool:
        """Whether we are looking into what was chosen."""
        return self._looking

    @Property(bool, notify=changed)
    def chosen(self) -> bool:
        """Whether there are files to be read."""
        return self._incoming is not None

    @Property(QObject, constant=True)
    def files(self) -> QObject:
        """The files: ``name`` and ``size``."""
        return self._files

    @Property(str, notify=changed)
    def ignored(self) -> str:
        """Which files stay behind, so that nobody wonders where they went."""
        return ignored_line(self._incoming.ignored) if self._incoming else ""

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why the files could not be made into a book."""
        return self._failure

    @Slot("QList<QUrl>")
    def take(self, addresses: list[QUrl]) -> None:
        """Look into files and folders that were chosen, or dropped anywhere in the window."""
        paths = [Path(a.toLocalFile()) for a in addresses if a.isLocalFile()]
        self.hub.navigation.openNew()
        if self.busy or self._looking:
            self.hub.notices.tell("One book at a time: another one is being opened.")
            return
        if not paths:
            self.hub.notices.problem("Only files on this computer can be dropped here.")
            return
        self._looking = True
        self.changed.emit()
        self.hub.link.ask(lambda _: look_into(paths), self._looked, self._saw_nothing)

    def _looked(self, incoming: Incoming) -> None:
        self._forget()
        self._incoming = incoming
        self._files.show([{"name": f.shown, "size": size(f.size)} for f in incoming.files])
        self.changed.emit()

    def _saw_nothing(self, error: RecitaraError) -> None:
        self._looking = False
        self.hub.notices.problem(error)
        self.changed.emit()

    @Slot()
    def startOver(self) -> None:  # noqa: N802
        """Choose something else."""
        self._forget()
        self.changed.emit()

    def _forget(self) -> None:
        self._looking = False
        self._incoming = None
        self._options = IngestOptions()
        self._failure = ""
        self._files.show([])
        self._try_pattern()

    # ---- how to read them ----

    @Property("QVariantMap", notify=changed)
    def options(self) -> dict[str, Any]:
        """The choices, named as in ``IngestOptions``."""
        return self._options.model_dump()

    @Slot(str, "QVariant")
    def setOption(self, name: str, value: object) -> None:  # noqa: N802
        """Change one of them."""
        self._options = self._options.model_copy(update={name: value})
        if name == "chapter_pattern":
            self._pattern_pause.start()
        self.changed.emit()

    def _try_pattern(self) -> None:
        """Have a worker look for the headings: a long book has many lines."""
        incoming, pattern = self._incoming, self._options.chapter_pattern
        if incoming is None or not pattern.strip():
            self._show_headings(PatternPreview())
            return

        def found(preview: PatternPreview) -> None:
            if incoming is self._incoming and pattern == self._options.chapter_pattern:
                self._show_headings(preview)

        self.hub.link.ask(
            lambda _: preview_pattern(incoming.text, pattern, in_blocks=incoming.in_blocks),
            found,
            self.hub.notices.problem,
        )

    def _show_headings(self, preview: PatternPreview) -> None:
        self._preview = preview
        self._headings.show(
            [
                {"line": f"line {number(heading.line)}", "text": heading.text}
                for heading in self._preview.matches[:_SHOWN_HEADINGS]
            ]
        )
        self.changed.emit()

    @Property(str, notify=changed)
    def patternError(self) -> str:  # noqa: N802
        """What is wrong with the pattern for headings."""
        return self._preview.error

    @Property(str, notify=changed)
    def patternFinds(self) -> str:  # noqa: N802
        """What the pattern finds in the first file."""
        if not self._incoming or not self._options.chapter_pattern.strip():
            return ""
        return describe_preview(self._preview, text_known=bool(self._incoming.text))

    @Property(QObject, constant=True)
    def headings(self) -> QObject:
        """The headings it finds: ``line`` and ``text``."""
        return self._headings

    @Slot()
    def add(self) -> None:
        """Make a book of the files and open it."""
        if self._incoming is None:
            return
        paths, options = self._incoming.given, self._options

        def create(client: Client, *, reuse: bool) -> NewProject:
            return client.create_project(paths, options, reuse=reuse)

        def refused(reason: str) -> None:
            self._failure = reason

        self._failure = ""
        self._create("add", create, refused, self._forget)
