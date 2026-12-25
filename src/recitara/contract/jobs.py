"""Long-running work, as everybody sees it."""

from datetime import datetime
from enum import StrEnum

from pydantic import AwareDatetime, Field

from recitara.contract.outcomes import AnyOutcome
from recitara.domain.base import Model

_SETTLED_SHARE = 0.02
_SETTLED_S = 20.0


class JobKind(StrEnum):
    """What a job does."""

    ANALYSE = "analyse"
    RENDER = "render"
    EXPORT = "export"
    MAKE = "make"
    """All three, one after the other, as far as they are needed."""
    INSTALL_ENGINE = "install_engine"
    DOWNLOAD = "download"
    """Fetching something in advance that is no engine."""

    @property
    def words(self) -> str:
        """The kind as part of a sentence: 'until … “Emma” is finished'."""
        return {
            JobKind.ANALYSE: "reading",
            JobKind.RENDER: "recording",
            JobKind.EXPORT: "exporting",
            JobKind.MAKE: "making",
            JobKind.INSTALL_ENGINE: "installing",
            JobKind.DOWNLOAD: "downloading",
        }[self]


class JobState(StrEnum):
    """Where a job is in its life."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Question(Model):
    """One question that waits for an answer."""

    number: int = Field(description="Counts the questions, so that a new one is noticed")
    text: str = Field(description="To be pasted into a chat as it is")
    answer_file: str = Field(description="Where the answer may also be saved by hand")
    refusals: int = Field(
        default=0, description="How many answers to it could not be used; the question stays"
    )
    refused: str = Field(default="", description="Why the last of them could not be used")
    complaint: str = Field(default="", description="The same as a message to the chat")
    note: str = Field(
        default="", description="What became of the question before, if no answer to it was usable"
    )


class Step(Model):
    """One of several parts of a job."""

    kind: JobKind
    number: int = Field(ge=1)
    of: int = Field(ge=1)
    started_at: AwareDatetime


class Job(Model):
    """A job as everybody sees it."""

    id: str
    kind: JobKind
    subject: str = Field(description="Project id; engine id for an installation; id of a download")
    state: JobState = JobState.QUEUED
    step: Step | None = Field(
        default=None, description="Set for a job with several parts; `done` counts within it"
    )
    stage: str = ""
    done: int = 0
    total: int = 0
    message: str = ""
    chapter: int | None = Field(default=None, description="Index of the chapter being recorded")
    line: str = Field(default="", description="What is being said right now")
    question: Question | None = Field(
        default=None, description="Waits for an answer made by hand; see `POST …/answer`"
    )
    error: str = ""
    bug: bool = Field(default=False, description="Failed because of a mistake in Recitara")
    interrupted: bool = Field(default=False, description="Failed because Recitara was closed")
    result: AnyOutcome | None = None
    created_at: AwareDatetime
    started_at: AwareDatetime | None = Field(default=None, description="When its turn came")
    finished_at: AwareDatetime | None = None

    @property
    def finished(self) -> bool:
        """Whether nothing more will happen."""
        return self.state not in {JobState.QUEUED, JobState.RUNNING}

    @property
    def share(self) -> float:
        """How much of the job, or of its current step, is done: from 0 to 1."""
        return min(1.0, self.done / self.total) if self.total > 0 else 0.0

    def seconds_left(self, now: datetime) -> float | None:
        """Estimate when the job, or its current step, will be done.

        ``None`` while nobody can know: an estimate from the first moments would jump about,
        and how long a person takes to answer is nobody's business to guess.
        """
        began = self.step.started_at if self.step else self.started_at
        if self.state is not JobState.RUNNING or self.question or began is None:
            return None
        passed = (now - began).total_seconds()
        if self.share < _SETTLED_SHARE or passed < _SETTLED_S:
            return None
        return passed / self.share * (1 - self.share)
