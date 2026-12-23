"""Runs long use cases one after the other and lets anybody watch.

One at a time, because a speech model wants the whole machine. Jobs that wait for a person
have a lane of their own, so that nothing queues behind somebody's lunch break, and so have those
that take a moment. ``Queues`` says whose turn it is.

Watchers look at the latest state a few times a second instead of being sent every step: a
fast job cannot flood them, a slow one cannot be held up by them, and whoever comes late
sees where things are.
"""

import logging
import secrets
import threading
from collections.abc import Callable
from pathlib import Path

from filelock import FileLock, Timeout

from recitara.contract.errors import BusyError, NotFoundError, NotReadyError, explain
from recitara.contract.jobs import Job, JobKind, JobState, Step
from recitara.ports import CancelledByUserError
from recitara.project.by_hand import Mailbox
from recitara.project.journal import interrupted, journal_file, read_journal, write_journal
from recitara.project.manifest import now
from recitara.project.waiting import Entry, Lane, NeedsTheMachineError, Queues, Turn, Work

log = logging.getLogger(__name__)

_REMEMBERED = 50
_QUIET_AFTER_S = 30.0
_BUG = "Something went wrong inside Recitara."


class JobRunner:
    """The queues and their workers.

    ``on_quiet`` is called again and again while the machine has nothing to do, for
    clearing up. ``wait_s`` is how long to wait for a predecessor that is just ending.
    """

    def __init__(
        self,
        journal: Path | None = None,
        *,
        on_quiet: Callable[[], None] | None = None,
        quiet_after_s: float = _QUIET_AFTER_S,
        wait_s: float = 0,
    ) -> None:
        self._journal = journal or journal_file()
        self._journal.parent.mkdir(parents=True, exist_ok=True)
        # Not bound to a thread: the service starts and stops in different ones.
        self._only_one = FileLock(self._journal.with_name(".jobs.lock"), thread_local=False)
        try:
            self._only_one.acquire(timeout=wait_s)
        except Timeout:
            raise BusyError(
                "Recitara is already working in this data folder, in another process that does "
                "not answer. End that process first."
            ) from None
        self._changed = threading.Condition()
        self._past = read_journal(self._journal)
        self._queues = Queues()
        self._on_quiet = on_quiet or (lambda: None)
        self._quiet_after_s = quiet_after_s
        self._closing = False
        self._over = False
        # Not forgiving, as later: whoever cannot write here now will not get far.
        write_journal(self._journal, self._past)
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

        A ``make`` that already runs is returned, too: somebody who presses the button twice
        wants one audiobook. Other running jobs are not: whoever has a chapter recorded again
        may have changed a line that the running job is past.

        ``request`` holds the parameters; only an equal request is the same request. The job
        runs in a copy of the caller's context.
        """
        with self._changed:
            for entry in self._queues.unfinished.values():
                # A ``make`` changes its lane with what is left to do, but not its aim.
                same_lane = entry.lane is lane or kind is JobKind.MAKE
                if same_lane and entry.answers(kind, subject, request):
                    return entry.seen()
            job = Job(
                id=secrets.token_hex(6),
                kind=kind,
                subject=subject,
                created_at=now(),
            )
            entry = Entry(job, work, request, lane)
            entry.job = job.model_copy(update={"message": self._queues.ahead(entry, lane)})
            self._queues.add(entry)
            self._save()
            self._changed.notify_all()
            return entry.job

    def get(self, job_id: str) -> Job:
        """Return the latest state of a job."""
        with self._changed:
            job = next((job for job in self._all() if job.id == job_id), None)
            entry = self._queues.unfinished.get(job_id)
        if job is None:
            raise NotFoundError("There is no such job.")
        return entry.seen() if entry else job

    def all(self, subject: str = "") -> list[Job]:
        """Return the remembered jobs, newest first, of one project or of all."""
        with self._changed:
            jobs = [*self._past, *(entry.seen() for entry in self._queues.unfinished.values())]
        return [job for job in reversed(jobs) if subject in {"", job.subject}]

    def unfinished(self) -> list[Job]:
        """Return what is running or waiting, in the order it was asked for."""
        with self._changed:
            return [entry.job for entry in self._queues.unfinished.values()]

    def answer(self, job_id: str, text: str) -> Job:
        """Hand in the answer a job waits for."""
        self.get(job_id)
        with self._changed:
            entry = self._queues.unfinished.get(job_id)
        if entry is None or entry.mailbox is None:
            raise NotReadyError("This job does not wait for an answer.")
        entry.mailbox.answer(text)
        return self.get(job_id)

    def cancel(self, job_id: str) -> Job:
        """Stop a job: at once if it is waiting, at its next step if it is running."""
        with self._changed:
            entry = self._queues.unfinished.get(job_id)
            if entry is None or entry.job.finished:
                return self.get(job_id)
            entry.cancel.set()
            if self._queues.withdraw(entry):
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
            self._queues.clear()
            for entry in self._queues.unfinished.values():
                entry.cancel.set()
            self._changed.notify_all()
        for worker in self._workers:
            worker.join(timeout_s)
        with self._changed:
            self._past = interrupted(self._all())
            self._queues.unfinished.clear()
            self._save()
            self._over = True
        self._only_one.release()

    # --- The workers -----------------------------------------------------------------

    def _run(self, lane: Lane) -> None:
        while not self._closing:
            with self._changed:
                self._changed.wait_for(
                    lambda: self._queues.next(lane) or self._closing, self._quiet_after_s
                )
                entry = self._queues.take(lane)
                if entry is not None and entry.turn is None:
                    self._update(entry, state=JobState.RUNNING, started_at=now(), message="")
                    self._save()
            if entry is None:
                if lane is Lane.MACHINE and not self._closing:
                    self._clear_up()
            elif entry.turn is not None:
                entry.turn.given.set()
                entry.turn.over.wait()  # The other worker is at it.
            else:
                self._work(entry)

    def _clear_up(self) -> None:
        try:
            self._on_quiet()
        except Exception:
            log.exception("clearing up failed")  # Never worth losing the worker for.

    def _work(self, entry: Entry) -> None:
        try:
            result = entry.context.run(entry.work, _JobProgress(self, entry))
        except NeedsTheMachineError:
            self._move_to_the_machine(entry)
        except CancelledByUserError:
            if not self._closing:  # Otherwise ``close`` writes down what happened.
                self._finish(entry, JobState.CANCELLED, message="Cancelled.")
        except BaseException as error:
            # Everything, because a worker that dies silently would block the queue.
            known, job = explain(error), entry.job
            if known is None:
                log.error("job %s (%s) failed", job.id, job.kind.value, exc_info=error)
                known = f"{_BUG} The log has details under “{job.id}”."
                self._finish(entry, JobState.FAILED, error=known, bug=True)
            else:
                log.warning("job %s (%s) failed: %s", job.id, job.kind.value, known)
                self._finish(entry, JobState.FAILED, error=known)
        else:
            message = result.summary if result else ""
            self._finish(entry, JobState.SUCCEEDED, result=result, message=message)
        finally:
            if entry.turn is not None:
                entry.turn.over.set()

    def _move_to_the_machine(self, entry: Entry) -> None:
        """Let a job begin again, in the queue in which it should have been."""
        with self._changed:
            if self._closing:
                return
            if entry.cancel.is_set():
                self._finish(entry, JobState.CANCELLED, message="Cancelled.")
                return
            entry.lane = Lane.MACHINE
            waits = {"state": JobState.QUEUED, "step": None, "started_at": None}
            self._update(entry, **waits, message=self._queues.ahead(entry, Lane.MACHINE))
            self._queues.line_up(entry, Lane.MACHINE)
            self._save()

    def _finish(self, entry: Entry, state: JobState, **values: object) -> None:
        with self._changed:
            self._update(entry, state=state, finished_at=now(), **values)
            if self._queues.unfinished.pop(entry.job.id, None):  # Unless ``close`` has settled it.
                self._past = [*self._past, entry.job][-_REMEMBERED:]
            self._save()

    def _update(self, entry: Entry, **values: object) -> None:
        with self._changed:
            entry.job = entry.job.model_copy(update=values)
            self._changed.notify_all()

    def _take_turn(self, entry: Entry) -> None:
        """Queue for the machine and return when it is free."""
        entry.turn = turn = Turn()
        with self._changed:
            self._update(entry, message=self._queues.ahead(entry, Lane.MACHINE))
            self._queues.line_up(entry, Lane.MACHINE)
            self._changed.notify_all()
        while not turn.given.wait(0.2):
            if entry.cancel.is_set():
                turn.over.set()
                raise CancelledByUserError("Cancelled.")

    # --- The journal -----------------------------------------------------------------

    def _all(self) -> list[Job]:
        return [*self._past, *(entry.job for entry in self._queues.unfinished.values())]

    def _save(self) -> None:
        """Write the list down for the service after us.

        A full disk must not end the queue. The list is worth less than the work, and the next
        change writes it again. After the end it belongs to somebody else, although a job that
        could not be stopped in time may still be finishing here.
        """
        if self._over:
            return
        try:
            write_journal(self._journal, self._all())
        except OSError as error:
            log.warning("the list of jobs could not be written: %s", error)


class _JobProgress:
    """What a use case reports to. Raises when the job should stop."""

    def __init__(self, runner: JobRunner, entry: Entry) -> None:
        self._runner = runner
        self._entry = entry

    def asks_through(self, mailbox: Mailbox) -> None:
        self._entry.mailbox = mailbox

    def begins(self, kind: JobKind, number: int, of: int) -> None:
        lane = self._entry.lane
        if lane is Lane.MOMENT and kind is not JobKind.EXPORT:
            raise NeedsTheMachineError
        if lane is Lane.PERSON and kind is not JobKind.ANALYSE:
            self._entry.mailbox = None
            if kind is JobKind.RENDER and self._entry.turn is None:
                self._runner._take_turn(self._entry)
        step = Step(kind=kind, number=number, of=of, started_at=now())
        self._runner._update(self._entry, step=step, stage="", done=0, total=0, message="")

    def now_at(self, chapter: int, line: str) -> None:
        self._runner._update(self._entry, chapter=chapter, line=line)

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        if self._entry.cancel.is_set():
            raise CancelledByUserError("Cancelled.")
        self._runner._update(self._entry, stage=stage, done=done, total=total, message=message)
