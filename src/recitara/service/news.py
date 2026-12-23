"""Finds out what is new since a client last looked."""

import time
from datetime import datetime

from recitara.contract.events import News
from recitara.contract.jobs import Job
from recitara.project.jobs import JobRunner
from recitara.project.store import ProjectStore

_PROJECTS_EVERY_S = 1.0


class Watch:
    """What one client knows already."""

    def __init__(self, runner: JobRunner, store: ProjectStore) -> None:
        self._runner = runner
        self._store = store
        self._jobs: dict[str, Job] = {}
        self._projects: dict[str, datetime] = {}
        self._looked_at = 0.0

    def everything(self) -> News:
        """Say how things are."""
        self._jobs = {job.id: job for job in self._runner.all()}
        self._projects = self._store.changed_at()
        self._looked_at = time.monotonic()
        return News(complete=True, jobs=tuple(self._jobs.values()), projects=dict(self._projects))

    def changes(self) -> News | None:
        """Say what is different now, or ``None``. Projects are looked at once a second."""
        jobs = {job.id: job for job in self._runner.all()}
        changed = tuple(job for job in jobs.values() if self._jobs.get(job.id) != job)
        self._jobs = jobs
        projects = self._changed_projects()
        return News(jobs=changed, projects=projects) if changed or projects else None

    def _changed_projects(self) -> dict[str, datetime | None]:
        if time.monotonic() - self._looked_at < _PROJECTS_EVERY_S:
            return {}
        self._looked_at = time.monotonic()
        before, self._projects = self._projects, self._store.changed_at()
        gone: dict[str, datetime | None] = dict.fromkeys(before.keys() - self._projects.keys())
        return gone | {
            name: when for name, when in self._projects.items() if before.get(name) != when
        }
