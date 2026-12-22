"""Runs long use cases one after the other and lets anybody watch.

One worker, because a speech model wants the whole machine. Watchers look at the latest
state a few times a second instead of being sent every step: a fast job cannot flood them,
a slow one cannot be held up by them, and whoever comes late sees where things are.
"""

import logging
import secrets
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from filelock import FileLock, Timeout
from pydantic import AwareDatetime, Field, ValidationError

from recitara.domain.base import Model
from recitara.paths import home_dir
from recitara.ports import CancelledByUserError, Progress
from recitara.project.errors import BusyError, NotFoundError, explain
from recitara.project.files import write_atomically
from recitara.project.manifest import now
from recitara.project.outcome import Outcome

log = logging.getLogger(__name__)

_REMEMBERED = 50
_INTERRUPTED = "Recitara was closed while this was running. Start it again: finished work is kept."


class JobKind(StrEnum):
    """What a job does."""

    ANALYSE = "analyse"
    RENDER = "render"
    EXPORT = "export"
    INSTALL_ENGINE = "install_engine"


class JobState(StrEnum):
    """Where a job is in its life."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(Model):
    """A job as everybody sees it."""

    id: str
    kind: JobKind
    subject: str = Field(description="Project id, or engine id for an installation")
    state: JobState = JobState.QUEUED
    stage: str = ""
    done: int = 0
    total: int = 0
    message: str = ""
    chapter: int | None = Field(default=None, description="Index of the chapter being recorded")
    line: str = Field(default="", description="What is being said right now")
    error: str = ""
    interrupted: bool = Field(default=False, description="Failed because Recitara was closed")
    result: Outcome | None = None
    created_at: AwareDatetime = Field(default_factory=now)
    started_at: AwareDatetime | None = Field(default=None, description="When its turn came")
    finished_at: AwareDatetime | None = None

    @property
    def finished(self) -> bool:
        """Whether nothing more will happen."""
        return self.state not in {JobState.QUEUED, JobState.RUNNING}


class _Journal(Model):
    jobs: tuple[Job, ...] = ()


Work = Callable[[Progress], Outcome | None]


@dataclass
class _Entry:
    job: Job
    work: Work
    request: str
    cancel: threading.Event = field(default_factory=threading.Event)


class JobRunner:
    """The queue and its worker."""

    def __init__(self, journal: Path | None = None) -> None:
        self._journal = journal or home_dir() / "jobs.json"
        self._journal.parent.mkdir(parents=True, exist_ok=True)
        # Not bound to a thread: a web server starts and stops in different ones.
        self._only_one = FileLock(self._journal.with_name(".jobs.lock"), thread_local=False)
        try:
            self._only_one.acquire(timeout=0)
        except Timeout:
            raise BusyError(
                "Recitara is already running. Use the window that is open, or close it first."
            ) from None
        self._changed = threading.Condition()
        self._past = _interrupted(_read(self._journal))
        self._entries: dict[str, _Entry] = {}
        self._queue: deque[_Entry] = deque()
        self._closing = False
        self._save()
        self._worker = threading.Thread(target=self._run, name="jobs", daemon=True)
        self._worker.start()

    # --- For callers -----------------------------------------------------------------

    def submit(self, kind: JobKind, subject: str, work: Work, *, request: str = "") -> Job:
        """Add a job. Asking again for what is still waiting returns the waiting job.

        ``request`` holds the parameters; only an equal request is the same request.
        """
        with self._changed:
            for entry in self._queue:
                if (entry.job.kind, entry.job.subject, entry.request) == (kind, subject, request):
                    return entry.job
            job = Job(id=secrets.token_hex(6), kind=kind, subject=subject)
            entry = _Entry(job, work, request)
            self._entries[entry.job.id] = entry
            self._queue.append(entry)
            self._save()
            self._changed.notify_all()
            return entry.job

    def get(self, job_id: str) -> Job:
        """Return the latest state of a job."""
        with self._changed:
            job = next((job for job in self._all() if job.id == job_id), None)
        if job is None:
            raise NotFoundError("There is no such job.")
        return job

    def all(self, subject: str = "") -> list[Job]:
        """Return the remembered jobs, newest first, of one project or of all."""
        with self._changed:
            jobs = self._all()
        return [job for job in reversed(jobs) if subject in {"", job.subject}]

    def cancel(self, job_id: str) -> Job:
        """Stop a job: at once if it is waiting, at its next step if it is running."""
        with self._changed:
            entry = self._entries.get(job_id)
            if entry is None or entry.job.finished:
                return self.get(job_id)
            entry.cancel.set()
            if entry in self._queue:
                self._queue.remove(entry)
                self._finish(entry, JobState.CANCELLED, message="Cancelled before it started.")
            else:
                self._update(entry, message="Stopping …")
            return entry.job

    def wait(self, job_id: str, timeout_s: float) -> Job:
        """Block until a job is finished or the time is up."""
        with self._changed:
            self._changed.wait_for(lambda: self.get(job_id).finished, timeout=timeout_s)
            return self.get(job_id)

    def close(self, timeout_s: float = 10) -> None:
        """Stop the worker. What was running or waiting is recorded as interrupted."""
        with self._changed:
            self._closing = True
            self._queue.clear()
            for entry in self._entries.values():
                entry.cancel.set()
            self._changed.notify_all()
        self._worker.join(timeout_s)
        with self._changed:
            self._past = _interrupted(self._all())
            self._entries.clear()
            self._save()
        self._only_one.release()

    # --- The worker ------------------------------------------------------------------

    def _run(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._queue or self._closing)
                if self._closing:
                    return
                entry = self._queue.popleft()
                self._update(entry, state=JobState.RUNNING, started_at=now())
                self._save()
            self._work(entry)

    def _work(self, entry: _Entry) -> None:
        try:
            result = entry.work(_JobProgress(self, entry))
        except CancelledByUserError:
            if not self._closing:  # Otherwise ``close`` writes down what happened.
                self._finish(entry, JobState.CANCELLED, message="Cancelled.")
        except BaseException as error:
            # Everything, because a worker that dies silently would block the queue.
            self._finish(entry, JobState.FAILED, error=self._told(entry.job, error))
        else:
            plain = Outcome(summary=result.summary, warnings=result.warnings) if result else None
            message = plain.summary if plain else ""
            self._finish(entry, JobState.SUCCEEDED, result=plain, message=message)

    def _told(self, job: Job, error: BaseException) -> str:
        if message := explain(error):
            log.warning("job %s (%s) failed: %s", job.id, job.kind.value, message)
            return message
        log.error("job %s (%s) failed", job.id, job.kind.value, exc_info=error)
        return f"Something went wrong inside Recitara. The log has details under “{job.id}”."

    def _finish(self, entry: _Entry, state: JobState, **values: object) -> None:
        with self._changed:
            self._update(entry, state=state, finished_at=now(), **values)
            if self._entries.pop(entry.job.id, None):  # Unless ``close`` has settled it.
                self._past = [*self._past, entry.job][-_REMEMBERED:]
            self._save()

    def _update(self, entry: _Entry, **values: object) -> None:
        with self._changed:
            entry.job = entry.job.model_copy(update=values)
            self._changed.notify_all()

    # --- The journal -----------------------------------------------------------------

    def _all(self) -> list[Job]:
        return [*self._past, *(entry.job for entry in self._entries.values())]

    def _save(self) -> None:
        journal = _Journal(jobs=tuple(self._all()))
        write_atomically(self._journal, journal.model_dump_json(indent=2).encode())


class _JobProgress:
    """What a use case reports to. Raises when the job should stop."""

    def __init__(self, runner: JobRunner, entry: _Entry) -> None:
        self._runner = runner
        self._entry = entry

    def now_at(self, chapter: int, line: str) -> None:
        self._runner._update(self._entry, chapter=chapter, line=line)

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        if self._entry.cancel.is_set():
            raise CancelledByUserError("Cancelled.")
        self._runner._update(self._entry, stage=stage, done=done, total=total, message=message)


def _read(journal: Path) -> list[Job]:
    try:
        return list(_Journal.model_validate_json(journal.read_bytes()).jobs)
    except FileNotFoundError:
        return []
    except (OSError, ValidationError):
        log.warning("the list of past jobs could not be read and starts afresh")
        return []


def _interrupted(jobs: list[Job]) -> list[Job]:
    """Whatever had not finished when the program ended never will."""
    lost = {
        "state": JobState.FAILED,
        "error": _INTERRUPTED,
        "interrupted": True,
        "finished_at": now(),
    }
    return [job if job.finished else job.model_copy(update=lost) for job in jobs]
