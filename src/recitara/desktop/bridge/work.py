"""Everything that goes on in the background or did, for any book, and the service that does it."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.link import LinkState
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import work as says
from recitara.desktop.model.job_progress import headline, progress_line

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIRST = 20
"""How many of the past are shown before somebody asks for the rest."""


@QmlElement
@QmlUncreatable("The settings have one.")
class WorkBridge(Bridge):
    """What runs, what waits, what is over with its result or its error, and the service."""

    changed = Signal()

    def __init__(
        self, hub: Hub, title_of: Callable[[str], str], parent: QObject | None = None
    ) -> None:
        super().__init__(hub, parent)
        self._title_of = title_of
        self._everything = False
        self._stopping: set[str] = set()
        self._active = Rows(
            ("job", "work", "detail", "timeLeft", "share", "unsized", "waiting", "stopping"),
            key="job",
            parent=self,
        )
        self._past = Rows(("job", "heading", "when", "text", "failed"), key="job", parent=self)
        hub.jobs.changed.connect(self._update)
        hub.jobs.tick.connect(self._update)
        hub.link.state_changed.connect(self._update)
        self._likes(hub.services.health, hub.services.engines)

    def _update(self) -> None:
        self._active.show([self._row(job) for job in self.hub.jobs.active])
        done = says.past(self.hub.jobs.all)
        shown = done if self._everything else done[:_FIRST]
        self._past.show([says.describe_past(job, self._name(job)) for job in shown])
        super()._update()

    def _name(self, job: Job) -> str:
        engines = self.hub.services.engines.value or []
        known = next((e.info.name for e in engines if e.info.id == job.subject), "")
        return (
            known if job.kind is JobKind.INSTALL_ENGINE and known else self._title_of(job.subject)
        )

    def _with_titles(self, message: str) -> str:
        """Call the books that others wait for by their titles. The service knows only ids."""
        for job in self.hub.jobs.active:
            message = message.replace(f"“{job.subject}”", f"“{self._name(job)}”")
        return message

    def _row(self, job: Job) -> dict[str, Any]:
        return {
            "job": job.id,
            "work": headline(job, self._name(job)),
            "detail": self._with_titles(job.message),
            "timeLeft": progress_line(job, now()),
            "share": job.share,
            "unsized": job.total == 0,
            "waiting": job.state is JobState.QUEUED,
            "stopping": job.id in self._stopping,
        }

    # ---- work ----

    @Property(QObject, constant=True)
    def active(self) -> QObject:
        """What runs or waits, as ``JobStatus`` shows it."""
        return self._active

    @Property(bool, notify=changed)
    def idle(self) -> bool:
        """Whether nothing runs or waits."""
        return not self.hub.jobs.active

    @Property(QObject, constant=True)
    def past(self) -> QObject:
        """What is over: ``heading``, ``when``, ``text``, ``failed``."""
        return self._past

    @Property(bool, notify=changed)
    def anyPast(self) -> bool:  # noqa: N802
        """Whether anything was ever done."""
        return bool(self._past.rows)

    @Property(int, notify=changed)
    def older(self) -> int:
        """How many more there are than are shown."""
        return len(says.past(self.hub.jobs.all)) - len(self._past.rows)

    @Slot()
    def showOlder(self) -> None:  # noqa: N802
        """Show all of them."""
        self._everything = True
        self._update()

    @Slot(str)
    def stop(self, job: str) -> None:
        """Stop something. What is finished is kept."""
        found = next((j for j in self.hub.jobs.active if j.id == job), None)
        if found:
            self._stopping.add(job)
            self.hub.jobs.cancel(found, self.hub.notices.problem)
            self._update()

    # ---- the service ----

    @Property(bool, notify=changed)
    def running(self) -> bool:
        """Whether there is a background service right now."""
        return self.hub.link.state is LinkState.READY

    @Property(str, notify=changed)
    def service(self) -> str:
        """How it is."""
        health = self.hub.services.health.value if self.running else None
        return says.describe_service(health, len(self.hub.jobs.active))

    @Property(str, notify=changed)
    def beforeEnding(self) -> str:  # noqa: N802
        """What ending it would stop, for the question before; empty if it has nothing to do."""
        work = [headline(job, self._name(job)) for job in self.hub.jobs.active]
        return says.before_ending(work) if work else ""

    @Slot()
    def end(self) -> None:
        """End the service, and stop what it does. The page has asked before."""
        self._do("end", lambda client: client.quit(stop_work=True))

    @Slot()
    def begin(self) -> None:
        """Start it again. Asking for anything does."""
        self._do("begin", lambda client: client.health())
