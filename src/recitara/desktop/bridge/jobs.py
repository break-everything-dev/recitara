"""Every job the service works on or has finished, always up to date."""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime

from PySide6.QtCore import QObject, QTimer, Signal

from recitara.contract.events import News
from recitara.contract.jobs import Job, Question
from recitara.desktop.bridge.link import Link
from recitara.ports import RecitaraError

_TICK_MS = 5000


class Jobs(QObject):
    """Follows the news. ``changed`` names the book or engine a job is about."""

    changed = Signal(str)
    ended = Signal(object)
    """A ``Job`` we saw at work has come to its end."""
    asked = Signal(object)
    """A ``Job`` has a question that it did not have before."""
    tick = Signal()
    """Every few seconds while something runs: the time left has to be worded anew."""

    def __init__(self, link: Link, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._link = link
        self._jobs: dict[str, Job] = {}
        self._clock = QTimer(self, interval=_TICK_MS)
        self._clock.timeout.connect(self.tick)
        link.news.connect(self._hear)

    def _hear(self, news: News) -> None:
        if news.complete:
            gone = set(self._jobs) - {job.id for job in news.jobs}
            subjects = {self._jobs.pop(job).subject for job in gone}
            for subject in subjects:
                self.changed.emit(subject)
        # Oldest first, so that whoever listens hears things in the order they happened.
        for job in reversed(news.jobs):
            self.remember(job)

    def remember(self, job: Job) -> None:
        """Take in the newest state of a job, from the news or from an answer."""
        before = self._jobs.get(job.id)
        if before == job or (before and before.finished and not job.finished):
            return  # An answer may be older than the news that overtook it.
        self._jobs[job.id] = job
        if any(self.active) != self._clock.isActive():
            if self._clock.isActive():
                self._clock.stop()
            else:
                self._clock.start()
        self.changed.emit(job.subject)
        if before and not before.finished and job.finished:
            self.ended.emit(job)
        question = before.question if before else None
        if job.question and (question is None or _which(question) != _which(job.question)):
            self.asked.emit(job)

    @property
    def active(self) -> list[Job]:
        """What is running or waits for its turn; the running ones first."""
        unfinished = (job for job in self._jobs.values() if not job.finished)
        return sorted(unfinished, key=lambda j: (j.started_at is None, j.created_at))

    @property
    def all(self) -> list[Job]:
        """Everything the service remembers, finished or not."""
        return list(self._jobs.values())

    def latest(self, subject: str) -> Job | None:
        """Return the active job of a book or an engine, or else the last one."""
        jobs = [job for job in self._jobs.values() if job.subject == subject]
        return max(jobs, key=lambda j: (not j.finished, j.created_at), default=None)

    def cancel(self, job: Job, refused: Callable[[RecitaraError], None]) -> None:
        """Stop a job. What was finished is kept."""
        self._link.ask(lambda client: client.cancel(job.id), self.remember, refused)

    def cancel_all(self, jobs: Iterable[Job], refused: Callable[[RecitaraError], None]) -> None:
        """Stop several jobs."""
        for job in jobs:
            self.cancel(job, refused)


def _which(question: Question) -> tuple[int, int]:
    """Tell a question from the same one after an answer that could not be used."""
    return question.number, question.refusals


def now() -> datetime:
    """Return the current time, as the service writes times."""
    return datetime.now(UTC)
