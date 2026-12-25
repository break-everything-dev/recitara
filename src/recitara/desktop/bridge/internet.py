"""The page of the settings that says what goes over the internet, and can forbid it."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.internet import contacts, items
from recitara.desktop.model.job_progress import describe_job, progress_line
from recitara.internet import said_by_variable

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = (
    "item", "name", "about", "source", "status", "here",
    "working", "waiting", "work", "detail", "share", "unsized", "timeLeft", "failure",
)  # fmt: skip


@QmlElement
@QmlUncreatable("The settings have one.")
class InternetBridge(Bridge):
    """Whether Recitara may go online, whom it can contact, and what can be fetched in advance."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._ended: set[str] = set()
        self._items = Rows(_FIELDS, key="item", parent=self)
        self._said = said_by_variable()
        self._needs(hub.services.config, hub.services.downloads)
        hub.jobs.changed.connect(self._work_changed)
        hub.jobs.ended.connect(self._work_ended)
        hub.jobs.tick.connect(self._update)

    def _update(self) -> None:
        known = self.hub.services.downloads.value or []
        self._items.show([{**item._asdict(), **self._work(item.item)} for item in items(known)])
        super()._update()

    def _work_changed(self, subject: str) -> None:
        if any(row["item"] == subject for row in self._items.rows):
            self._update()

    def _work_ended(self, job: Job) -> None:
        # A failure from another day is no news, so only those we have seen are shown.
        if job.kind in {JobKind.DOWNLOAD, JobKind.INSTALL_ENGINE}:
            self._ended.add(job.id)
            self._update()

    def _job(self, item: str) -> Job | None:
        job = self.hub.jobs.latest(item)
        return job if job and job.kind in {JobKind.DOWNLOAD, JobKind.INSTALL_ENGINE} else None

    def _work(self, item: str) -> dict[str, Any]:
        job = self._job(item)
        working = job if job and not job.finished else None
        failed = job and job.state is JobState.FAILED and job.id in self._ended
        return {
            "working": working is not None,
            "waiting": working is not None and working.state is JobState.QUEUED,
            "work": describe_job(working) if working else "",
            "detail": working.message if working else "",
            "share": working.share if working else 0.0,
            "unsized": working is not None and working.total == 0,
            "timeLeft": progress_line(working, now()) if working else "",
            "failure": describe_job(job) if job and failed else "",
        }

    # ---- whether ----

    @Property(bool, notify=changed)
    def offline(self) -> bool:
        """Whether Recitara stays offline."""
        config = self.hub.services.config.value
        return self._said if self._said is not None else config is not None and config.offline

    @Property(bool, constant=True)
    def fixed(self) -> bool:
        """Whether the environment decides that, so that a switch would be of no use."""
        return self._said is not None

    @Slot(bool)
    def setOffline(self, offline: bool) -> None:  # noqa: N802
        """Forbid the internet to Recitara, or allow it."""
        self.hub.services.configure({"offline": offline}, refused=self.hub.notices.problem)

    # ---- what ----

    @Property("QVariantList", constant=True)
    def hosts(self) -> list[dict[str, str]]:
        """Everybody who can be contacted: ``host``, ``purpose``, ``trigger``, ``note``."""
        return [contact._asdict() for contact in contacts()]

    @Property(QObject, constant=True)
    def items(self) -> QObject:
        """What can be fetched in advance, and how far that is."""
        return self._items

    @Slot(str)
    def fetch(self, item: str) -> None:
        """Fetch one of these. It goes on in the background."""
        self._start(f"fetch {item}", lambda client: client.download(item))

    @Slot(str)
    def stop(self, item: str) -> None:
        """Stop that. What has been fetched is kept."""
        job = self._job(item)
        if job:
            self.hub.jobs.cancel(job, self.hub.notices.problem)
