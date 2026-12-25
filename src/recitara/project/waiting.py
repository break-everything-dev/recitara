"""A job on its way through the queues, and whose turn it is."""

import threading
from collections import deque
from collections.abc import Callable, Iterator
from contextvars import Context, copy_context
from dataclasses import dataclass, field
from enum import StrEnum

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.outcomes import AnyOutcome
from recitara.ports import Progress
from recitara.project.by_hand import Mailbox

Work = Callable[[Progress], AnyOutcome | None]


class Lane(StrEnum):
    """What a job needs all to itself."""

    MACHINE = "machine"
    """Processor, memory, graphics card. The rule."""
    PERSON = "person"
    """Somebody who answers questions by hand. That may take days, and the machine is free."""
    MOMENT = "moment"
    """Seconds, and little of the machine: writing files. It goes on beside a recording."""


@dataclass
class Turn:
    """A place in the machine's queue for a job that no longer needs a person."""

    given: threading.Event = field(default_factory=threading.Event)
    over: threading.Event = field(default_factory=threading.Event)


@dataclass(eq=False)
class Entry:
    """A job with everything needed to run it."""

    job: Job
    work: Work
    request: str
    lane: Lane
    context: Context = field(default_factory=copy_context)
    """Where the job was asked for. It holds the keys of whoever asked."""
    cancel: threading.Event = field(default_factory=threading.Event)
    mailbox: Mailbox | None = None
    turn: Turn | None = None

    @property
    def book(self) -> str | None:
        """The book it works on, if it is about a book."""
        about_no_book = {JobKind.INSTALL_ENGINE, JobKind.DOWNLOAD}
        return None if self.job.kind in about_no_book else self.job.subject

    def answers(self, kind: JobKind, subject: str, request: str) -> bool:
        """Whether this job is what somebody asks for again, so that no other is needed."""
        same = (self.job.kind, self.job.subject, self.request) == (kind, subject, request)
        ahead = self.job.state is JobState.QUEUED or kind is JobKind.MAKE
        return same and ahead and not self.cancel.is_set()

    def seen(self) -> Job:
        """Return the job with the question it waits for, if any."""
        if self.mailbox is None or self.job.state is not JobState.RUNNING:
            return self.job
        return self.job.model_copy(update={"question": self.mailbox.pending()})


class NeedsTheMachineError(Exception):
    """Work that was thought to take a moment turned out to need the whole machine."""


class Queues:
    """Everybody who waits, and the rules by which they get their turn.

    Every lane has one worker, so what is in different lanes goes on side by side. But never two
    jobs about the same book: they would write to the same files, and the later one was asked for
    because of what the earlier one does.

    It is up to the runner to hold its lock around every call.
    """

    def __init__(self) -> None:
        self.unfinished: dict[str, Entry] = {}
        """What is running or waiting, by the id of the job, in the order it was asked for."""
        self._waiting: dict[Lane, deque[Entry]] = {lane: deque() for lane in Lane}

    def add(self, entry: Entry) -> None:
        """Let a new job wait in its lane."""
        self.unfinished[entry.job.id] = entry
        self._waiting[entry.lane].append(entry)

    def line_up(self, entry: Entry, lane: Lane) -> None:
        """Let a job that is under way wait in another lane, too."""
        self._waiting[lane].append(entry)

    def withdraw(self, entry: Entry) -> bool:
        """Take out a job that has not begun. Return whether there was still time for it."""
        if entry not in self._waiting[entry.lane]:
            return False
        self._waiting[entry.lane].remove(entry)
        return True

    def clear(self) -> None:
        """Forget who waits."""
        for queue in self._waiting.values():
            queue.clear()

    def next(self, lane: Lane) -> Entry | None:
        """Return whose turn it is in a lane, or ``None`` if nobody can begin.

        Whoever has to wait for an earlier job about the same book is overtaken. Not if that job
        takes a moment: then hours of work for another book would go first.
        """
        for entry in self._waiting[lane]:
            before = [] if entry.turn else list(self._before(entry))
            if not before:
                return entry
            if all(other.lane is Lane.MOMENT for other in before):
                return None
        return None

    def take(self, lane: Lane) -> Entry | None:
        """Do the same, and take them out of the queue."""
        entry = self.next(lane)
        if entry is not None:
            self._waiting[lane].remove(entry)
        return entry

    def ahead(self, entry: Entry, lane: Lane) -> str:
        """Say what a job has to wait for in a lane; nothing if it can begin."""
        others = [
            other
            for other in self.unfinished.values()
            if other is not entry and (other.lane is lane or self._same_book(entry, other))
        ]
        if not others:
            return ""
        last = others[-1]
        if last.lane is Lane.PERSON and last.turn is None:
            return f"Waits until the questions about “{last.job.subject}” are answered."
        return f"Waits until {last.job.kind.words} “{last.job.subject}” is finished."

    def _before(self, entry: Entry) -> Iterator[Entry]:
        """Everybody who has asked earlier for something about the same book."""
        for other in self.unfinished.values():
            if other is entry:
                return
            if self._same_book(entry, other):
                yield other

    @staticmethod
    def _same_book(one: Entry, other: Entry) -> bool:
        return one.book is not None and one.book == other.book
