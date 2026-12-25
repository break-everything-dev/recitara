"""The finished audiobook as files: writing them, finding them, taking them elsewhere."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.projects import OutputFile
from recitara.contract.wording.format import count, size
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.copying import copy_files
from recitara.desktop.bridge.folders import open_folder
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.job_progress import current_kind
from recitara.desktop.model.taking_away import Band, band, folder_name
from recitara.ports import RecitaraError

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The player has one.")
class TakeAwayBridge(Bridge):
    """At the top of the player, because it is what all of this was for."""

    changed = Signal()
    _copied = Signal(int)

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._failure = ""
        self._copying = ""
        self._files = Rows(("name", "size", "address"), key="name", parent=self)
        self._needs(book.project, book.chapters, book.output)
        book.job_changed.connect(self._update)
        self._copied.connect(self._tell_copied)

    def _update(self) -> None:
        self._files.show(
            [
                {
                    "name": file.name,
                    "size": size(file.size),
                    "address": QUrl.fromLocalFile(file.path).toString(),
                }
                for file in self._output
            ]
        )
        super()._update()

    @property
    def _output(self) -> list[OutputFile]:
        return self.book.output.value or []

    @Property("QVariantMap", notify=changed)
    def band(self) -> dict[str, Any]:
        """What there is, as in ``Band``."""
        project = self.book.project.value
        if project is None:
            return Band(False, "", "", "", "")._asdict()
        chapters = self.book.chapters.value or []
        exported, output = project.stages.exported, project.settings.output
        return band(self._output, chapters, exported, output)._asdict()

    @Property(QObject, constant=True)
    def files(self) -> QObject:
        """The files: ``name``, ``size``, and ``address`` for dragging them out."""
        return self._files

    @Property("QVariantList", notify=changed)
    def addresses(self) -> list[str]:
        """The addresses of all files, for dragging them out together."""
        return [row["address"] for row in self._files.rows]

    @Property(str, notify=changed)
    def folder(self) -> str:
        """Where they are."""
        return self.book.project.value.output_folder if self.book.project.value else ""

    # ---- writing ----

    @property
    def _job(self) -> Job | None:
        return self.book.job

    @Property(bool, notify=changed)
    def writing(self) -> bool:
        """Whether they are being written right now."""
        job = self._job
        return job is not None and not job.finished and current_kind(job) is JobKind.EXPORT

    @Property(bool, notify=changed)
    def canWrite(self) -> bool:  # noqa: N802
        """Whether nothing else is being done for the book."""
        return self._job is None or self._job.finished

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why they could not be written."""
        job = self._job
        if self._failure:
            return self._failure
        failed = job and job.kind is JobKind.EXPORT and job.state is JobState.FAILED
        return job.error if job and failed else ""

    @Slot()
    def write(self) -> None:
        """Write the files, with all chapters there are."""
        included = [c for c in self.book.chapters.value or [] if not c.excluded]
        recorded = [c.index for c in included if c.has_audio]
        # An audiobook with a hole in it must be asked for by naming its chapters.
        chapters = None if len(recorded) == len(included) else recorded

        def refused(error: RecitaraError) -> None:
            self._failure = str(error)
            self.changed.emit()

        self._failure = ""
        self._start(
            "write", lambda client: client.export(self.book.id, chapters=chapters), refused=refused
        )
        self.changed.emit()

    # ---- taking them away ----

    @Slot()
    def openFolder(self) -> None:  # noqa: N802
        """Show them in the file manager."""
        open_folder(self.hub.notices, self.folder, "There are no finished files yet.")

    @Property(str, notify=changed)
    def copying(self) -> str:
        """How far copying is; nothing while nothing is copied."""
        return self._copying

    @Slot(QUrl)
    @Slot(QUrl, str)
    def copyTo(self, folder: QUrl, only: str = "") -> None:  # noqa: N802
        """Copy all files into a folder, or ``only`` one of them."""
        project = self.book.project.value
        files = [Path(f.path) for f in self._output if only in {"", f.name}]
        if project is None or not files or self._copying:
            return
        own, target = folder_name(project.metadata.title), Path(folder.toLocalFile())
        self._total = len(files)
        self._tell_copied(0)

        def done(where: Path) -> None:
            self._copying = ""
            self.changed.emit()
            self.hub.notices.tell(
                f"{count(len(files), 'file')} copied to {where}",
                "Open the folder",
                lambda: open_folder(self.hub.notices, str(where), "The folder is gone."),
            )

        def refused(error: RecitaraError) -> None:
            self._copying = ""
            self.changed.emit()
            self.hub.notices.problem(error)

        self.hub.link.ask(
            lambda _: copy_files(files, target, own, self._copied.emit), done, refused
        )

    def _tell_copied(self, done: int) -> None:
        many = self._total > 1
        self._copying = f"Copying {done + 1} of {self._total}…" if many else "Copying…"
        self.changed.emit()
