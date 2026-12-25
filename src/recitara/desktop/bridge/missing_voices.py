"""Voices that somebody wants to hear and that are not on the computer yet."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Slot

from recitara.contract.jobs import Job, JobState
from recitara.contract.services import EngineEntry
from recitara.contract.wording.format import join, size
from recitara.desktop.bridge.jobs import Jobs
from recitara.desktop.bridge.link import Link
from recitara.desktop.bridge.notices import Notices

if TYPE_CHECKING:
    from recitara.client import Client


class MissingVoices(QObject):
    """Offers to download them, instead of only saying that nothing can be heard."""

    def __init__(self, link: Link, jobs: Jobs, notices: Notices) -> None:
        super().__init__(notices)
        self._link, self._notices = link, notices
        self._fetching: dict[str, str] = {}
        jobs.ended.connect(self._arrived)

    @Slot(str)
    def explain(self, reason: str) -> None:
        """Say why nothing is heard, and what one click can do about it."""

        def found(engines: Sequence[EngineEntry]) -> None:
            self._offer(reason, engines)

        self._link.ask(
            lambda client: client.engines(), found, lambda _: self._notices.problem(reason)
        )

    def _offer(self, reason: str, engines: Sequence[EngineEntry]) -> None:
        coming = (
            entry.info
            for entry in engines
            if entry.status.fetched_when_needed and entry.info.name in reason
        )
        engine = next(coming, None)
        if engine is None:
            self._notices.problem(reason)
        elif engine.id in self._fetching.values():
            self._notices.tell(f"The voices of {engine.name} are still being downloaded.")
        else:
            amount = f"{size(engine.download_mb * 1_000_000)} from {join(engine.hosts)}"
            self._notices.tell(
                f"{reason} They are {amount}.",
                "Download them now",
                lambda: self._fetch(engine.id, engine.name),
            )

    def _fetch(self, engine: str, name: str) -> None:
        def install(client: Client) -> Job:
            return client.install_engine(engine)

        def started(job: Job) -> None:
            self._fetching[job.id] = engine
            self._notices.tell(
                f"The voices of {name} are being downloaded. You can go on meanwhile."
            )

        self._link.ask(install, started, self._notices.problem)

    def _arrived(self, job: Job) -> None:
        if self._fetching.pop(job.id, None) is None:
            return
        if job.state is JobState.SUCCEEDED:
            self._notices.tell("The voices are here. You can hear them now.")
        elif job.error:
            self._notices.problem(job.error)
