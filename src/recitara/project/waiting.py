"""A job on its way through the queues."""

import threading
from collections.abc import Callable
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
