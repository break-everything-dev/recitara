"""Runs long use cases one after the other and lets anybody watch.

One at a time, because a speech model wants the whole machine. Jobs that wait for a person
have a lane of their own, so that nothing queues behind somebody's lunch break.

Watchers look at the latest state a few times a second instead of being sent every step: a
fast job cannot flood them, a slow one cannot be held up by them, and whoever comes late
sees where things are.
"""

import logging
import secrets
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from filelock import FileLock, Timeout

from recitara.paths import home_dir
from recitara.ports import CancelledByUserError, Progress
from recitara.project.by_hand import Mailbox
from recitara.project.errors import BusyError, NotFoundError, NotReadyError, explain
from recitara.project.job import (
    Job,
    JobKind,
    JobState,
    Lane,
    interrupted,
    read_journal,
    write_journal,
)
from recitara.project.manifest import now
from recitara.project.outcome import Outcome

log = logging.getLogger(__name__)

_REMEMBERED = 50
_QUIET_AFTER_S = 30.0

Work = Callable[[Progress], Outcome | None]


@dataclass
class _Entry:
    job: Job
    work: Work
    request: str
    lane: Lane
    cancel: threading.Event = field(default_factory=threading.Event)
    mailbox: Mailbox | None = None

    def seen(self) -> Job:
        """Return the job with the question it waits for, if any."""
        if self.mailbox is None or self.job.state is not JobState.RUNNING:
            return self.job
        return self.job.model_copy(update={"question": self.mailbox.pending()})


class JobRunner:
    """The queues and their workers.

    ``on_quiet`` is called again and again while the machine has nothing to do, for
    clearing up.
    """

    def __init__(
        self,
        journal: Path | None = None,
        *,
        on_quiet: Callable[[], None] | None = None,
        quiet_after_s: float = _QUIET_AFTER_S,
    ) -> None:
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
        self._past = read_journal(self._journal)
        self._entries: dict[str, _Entry] = {}
        self._queues: dict[Lane, deque[_Entry]] = {lane: deque() for lane in Lane}
        self._on_quiet = on_quiet or (lambda: None)
        self._quiet_after_s = quiet_after_s
        self._closing = False
        self._save()
        self._workers = [
            threading.Thread(target=self._run, args=(lane,), name=f"jobs-{lane}", daemon=True)
            for lane in Lane
        ]
        for worker in self._workers:
            worker.start()

    # --- For callers -----------------------------------------------------------------

    def submit(
        self,
        kind: JobKind,
        subject: str,
        work: Work,
        *,
        request: str = "",
        lane: Lane = Lane.MACHINE,
    ) -> Job:
        """Add a job. Asking again for what is still waiting returns the waiting job.

        ``request`` holds the parameters; only an equal request is the same request.
        """
        with self._changed:
            for entry in self._queues[lane]:
                if (entry.job.kind, entry.job.subject, entry.request) == (kind, subject, request):
                    return entry.job
            job = Job(
                id=secrets.token_hex(6), kind=kind, subject=subject, message=self._ahead(lane)
            )
            entry = _Entry(job, work, request, lane)
            self._entries[entry.job.id] = entry
            self._queues[lane].append(entry)
            self._save()
            self._changed.notify_all()
            return entry.job

    def _ahead(self, lane: Lane) -> str:
        """Say what a new job has to wait for."""
        before = [entry.job for entry in self._entries.values() if entry.lane is lane]
        if not before:
            return ""
        last = before[-1]
        if lane is Lane.PERSON:
            return f"Waits until the questions about “{last.subject}” are answered."
        return f"Waits until {last.kind.words} “{last.subject}” is finished."

    def get(self, job_id: str) -> Job:
        """Return the latest state of a job."""
        with self._changed:
            job = next((job for job in self._all() if job.id == job_id), None)
            entry = self._entries.get(job_id)
        if job is None:
            raise NotFoundError("There is no such job.")
        return entry.seen() if entry else job

    def all(self, subject: str = "") -> list[Job]:
        """Return the remembered jobs, newest first, of one project or of all."""
        with self._changed:
            jobs = [*self._past, *(entry.seen() for entry in self._entries.values())]
        return [job for job in reversed(jobs) if subject in {"", job.subject}]

    def answer(self, job_id: str, text: str) -> Job:
        """Hand in the answer a job waits for."""
        self.get(job_id)
        with self._changed:
            entry = self._entries.get(job_id)
        if entry is None or entry.mailbox is None:
            raise NotReadyError("This job does not wait for an answer.")
        entry.mailbox.answer(text)
        return self.get(job_id)

    def cancel(self, job_id: str) -> Job:
        """Stop a job: at once if it is waiting, at its next step if it is running."""
        with self._changed:
            entry = self._entries.get(job_id)
            if entry is None or entry.job.finished:
                return self.get(job_id)
            entry.cancel.set()
            if entry in self._queues[entry.lane]:
                self._queues[entry.lane].remove(entry)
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
        """Stop the workers. What was running or waiting is recorded as interrupted."""
        with self._changed:
            self._closing = True
            for queue in self._queues.values():
                queue.clear()
            for entry in self._entries.values():
                entry.cancel.set()
            self._changed.notify_all()
        for worker in self._workers:
            worker.join(timeout_s)
        with self._changed:
            self._past = interrupted(self._all())
            self._entries.clear()
            self._save()
        self._only_one.release()

    # --- The workers -----------------------------------------------------------------

    def _run(self, lane: Lane) -> None:
        queue = self._queues[lane]
        while not self._closing:
            with self._changed:
                self._changed.wait_for(lambda: queue or self._closing, self._quiet_after_s)
                entry = queue.popleft() if queue else None
                if entry is not None:
                    self._update(entry, state=JobState.RUNNING, started_at=now(), message="")
                    self._save()
            if entry is not None:
                self._work(entry)
            elif lane is Lane.MACHINE and not self._closing:
                self._clear_up()

    def _clear_up(self) -> None:
        try:
            self._on_quiet()
        except Exception:
            log.exception("clearing up failed")  # Never worth losing the worker for.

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
        write_journal(self._journal, self._all())


class _JobProgress:
    """What a use case reports to. Raises when the job should stop."""

    def __init__(self, runner: JobRunner, entry: _Entry) -> None:
        self._runner = runner
        self._entry = entry

    def asks_through(self, mailbox: Mailbox) -> None:
        self._entry.mailbox = mailbox

    def now_at(self, chapter: int, line: str) -> None:
        self._runner._update(self._entry, chapter=chapter, line=line)

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        if self._entry.cancel.is_set():
            raise CancelledByUserError("Cancelled.")
        self._runner._update(self._entry, stage=stage, done=done, total=total, message=message)
