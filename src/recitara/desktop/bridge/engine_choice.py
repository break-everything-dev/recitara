"""Which speech engine to use, for ``parts/EnginePicker.qml``. Settings and Make have one each."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.services import EngineEntry, Preferences
from recitara.contract.settings import list_settings
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.engine_trial import SAMPLE, EngineTrial
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.loudspeaker import Loudspeaker, Track
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.engines import (
    AUTOMATIC,
    FAMILIES,
    OWN_SERVER,
    automatic_engine,
    badges_of,
    engines_of,
    install_label,
    key_page,
    needs_of,
    obstacle,
    recommended_engine,
)
from recitara.desktop.model.job_progress import describe_job, progress_line

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = (
    "engine", "name", "summary", "bestFor", "needs", "licence", "homepage",
    "recommended", "badges", "usable", "obstacle", "keyPage", "ownServer",
    "install", "removable", "failure", "track",
    "installing", "waiting", "work", "detail", "share", "unsized", "timeLeft",
)  # fmt: skip


@QmlElement
@QmlUncreatable("A page with an EnginePicker makes one.")
class EngineChoice(Bridge):
    """Every engine, whether it is ready, and the one that was chosen.

    ``value`` returns the choice, ``choose`` hears of a new one. The page calls ``renew``
    whenever the choice may have changed.
    """

    changed = Signal()

    def __init__(
        self,
        hub: Hub,
        value: Callable[[], str],
        choose: Callable[[str], None],
        *,
        language: Callable[[], str] = lambda: "",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(hub, parent)
        self._value = value
        self._choose = choose
        self._language = language
        self._trial = EngineTrial(hub, self)
        self._ended: set[str] = set()
        self._rows = {f.tier: Rows(_FIELDS, key="engine", parent=self) for f in FAMILIES}
        hub.jobs.changed.connect(self._work_changed)
        hub.jobs.ended.connect(self._work_ended)
        hub.jobs.tick.connect(self.renew)
        self._needs(hub.services.engines)
        self._likes(hub.services.config)

    @Slot()
    def renew(self) -> None:
        """Look again at what is chosen, and at everything else."""
        self._update()

    def _update(self) -> None:
        for tier, rows in self._rows.items():
            rows.show([self._row(engine) for engine in engines_of(self._engines, tier)])
        super()._update()

    def _work_changed(self, subject: str) -> None:
        if any(engine.info.id == subject for engine in self._engines):
            self._update()

    def _work_ended(self, job: Job) -> None:
        # A failure from another day is no news, so only those we have seen are shown.
        if job.kind is JobKind.INSTALL_ENGINE:
            self._ended.add(job.id)
            self._update()

    # ---- what is chosen ----

    @property
    def _engines(self) -> list[EngineEntry]:
        return self.hub.services.engines.value or []

    @Property(str, notify=changed)
    def value(self) -> str:
        """Id of the chosen engine, or ``auto``."""
        return self._value()

    @Property("QVariantMap", notify=changed)
    def chosen(self) -> dict[str, Any]:
        """The one engine that is used: ``name``, ``summary``, ``obstacle``, ``found``."""
        engines, language = self._engines, self._language()
        picked = next((e for e in engines if e.info.id == self._value()), None)
        engine = picked or automatic_engine(engines, language)
        if engine is None:
            return {
                "found": False,
                "name": "No voices are ready yet",
                "summary": "Look at the list and install one. Some are quick to get.",
                "obstacle": "",
            }
        by_us = "" if picked else "The best one that is ready. "
        return {
            "found": True,
            "name": engine.info.name,
            "summary": by_us + engine.info.summary,
            "obstacle": obstacle(engine, language),
        }

    @Property(str, notify=changed)
    def automatic(self) -> str:
        """What "Choose for me" would take."""
        engine = automatic_engine(self._engines, self._language())
        if engine is None:
            return "No voices are ready yet. Install some below."
        return f"Takes the best one that is ready, at the moment {engine.info.name}."

    @Property("QVariantList", constant=True)
    def families(self) -> list[dict[str, Any]]:
        """The kinds of engine: ``title``, ``about``, and ``rows`` with the engines."""
        return [
            {"title": family.title, "about": family.about, "rows": self._rows[family.tier]}
            for family in FAMILIES
        ]

    @Property(EngineTrial, constant=True)
    def trial(self) -> QObject:
        """An engine and words of the user's own."""
        return self._trial

    # ---- a server of the user's own ----

    @Property(str, notify=changed)
    def serverAddress(self) -> str:  # noqa: N802
        """Where the user's own speech server is."""
        config = self.hub.services.config.value
        return config.speech_base_url if config else ""

    @Property(str, notify=changed)
    def serverModel(self) -> str:  # noqa: N802
        """Which model speaks there; empty for the usual one."""
        config = self.hub.services.config.value
        return config.speech_model if config else ""

    @Property(str, constant=True)
    def aboutServerModel(self) -> str:  # noqa: N802
        """What choosing another model does."""
        known = list_settings(Preferences(), Preferences())
        return next(setting.about for setting in known if setting.name == "speech_model")

    @Slot(str)
    def saveServerModel(self, model: str) -> None:  # noqa: N802
        """Let another model speak."""
        if model.strip() != self.serverModel:
            self.hub.services.configure(
                {"speech_model": model.strip()}, refused=self.hub.notices.problem
            )

    def _row(self, engine: EngineEntry) -> dict[str, Any]:
        info, status = engine.info, engine.status
        hindered = obstacle(engine, self._language())
        job = self._installation(info.id)
        working = job if job and not job.finished else None
        failed = job and job.state is JobState.FAILED and job.id in self._ended
        return {
            "engine": info.id,
            "name": info.name,
            "summary": info.summary,
            "bestFor": info.recommended_for,
            "needs": needs_of(info),
            "licence": info.licence,
            "homepage": info.homepage,
            "recommended": engine is recommended_engine(self._engines),
            "badges": badges_of(info),
            "usable": hindered == "",
            "obstacle": "" if working else hindered,
            "keyPage": "" if status.available else key_page(engine),
            "ownServer": info.id == OWN_SERVER,
            "install": install_label(info) if status.can_install and not working else "",
            "removable": status.can_remove,
            "installing": working is not None,
            "waiting": working is not None and working.state is JobState.QUEUED,
            "work": describe_job(working) if working else "",
            "detail": working.message if working else "",
            "share": working.share if working else 0.0,
            "unsized": working is not None and working.total == 0,
            "timeLeft": progress_line(working, now()) if working else "",
            "failure": describe_job(job) if job and failed else "",
            "track": f"engine {info.id}",
        }

    def _installation(self, engine: str) -> Job | None:
        job = self.hub.jobs.latest(engine)
        return job if job and job.kind is JobKind.INSTALL_ENGINE else None

    # ---- what the user can do ----

    @Slot(str)
    def choose(self, engine: str) -> None:
        """Use this engine from now on, or the best one for ``auto``."""
        if engine != self._value() and (engine == AUTOMATIC or self._known(engine)):
            self._choose(engine)

    def _known(self, engine: str) -> bool:
        return any(e.info.id == engine for e in self._engines)

    @Slot(str)
    def install(self, engine: str) -> None:
        """Fetch an engine and what it needs. It goes on in the background."""
        self._start(f"install {engine}", lambda client: client.install_engine(engine))

    @Slot(str)
    def stopInstalling(self, engine: str) -> None:  # noqa: N802
        """Stop that. What has been fetched is kept."""
        job = self._installation(engine)
        if job:
            self.hub.jobs.cancel(job, self.hub.notices.problem)

    @Property(Loudspeaker, constant=True)
    def loudspeaker(self) -> QObject:
        """Where engines are heard."""
        return self.hub.loudspeaker

    @Slot(str)
    def hear(self, engine: str) -> None:
        """Let an ordinary voice of an engine say something, or be quiet again."""
        self.hub.loudspeaker.toggle(
            Track(f"engine {engine}", lambda client: client.try_engine(engine, SAMPLE))
        )

    @Slot(str, str)
    def remove(self, engine: str, name: str) -> None:
        """Delete what installing an engine has brought. The page has asked before."""
        self._do(
            f"remove {engine}",
            lambda client: client.remove_engine(engine),
            lambda _: self.hub.services.engines.refresh(),
            said=f"{name} is removed. You can install it again at any time.",
        )

    @Slot(str)
    def saveServer(self, address: str) -> None:  # noqa: N802
        """Remember where the user's own speech server is."""
        self.hub.services.configure(
            {"speech_base_url": address.strip()},
            refused=self.hub.notices.problem,
            settled=lambda: self.hub.notices.tell("Address saved."),
        )
