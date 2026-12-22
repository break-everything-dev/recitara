"""What a job is, and how the list of jobs survives a restart."""

import logging
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, Field, ValidationError

from recitara.domain.base import Model
from recitara.project.by_hand import Question
from recitara.project.files import write_atomically
from recitara.project.manifest import now
from recitara.project.outcome import Outcome

log = logging.getLogger(__name__)

_INTERRUPTED = "Recitara was closed while this was running. Start it again: finished work is kept."


class JobKind(StrEnum):
    """What a job does."""

    ANALYSE = "analyse"
    RENDER = "render"
    EXPORT = "export"
    INSTALL_ENGINE = "install_engine"

    @property
    def words(self) -> str:
        """The kind as part of a sentence: 'until … “Emma” is finished'."""
        return {
            JobKind.ANALYSE: "reading",
            JobKind.RENDER: "recording",
            JobKind.EXPORT: "exporting",
            JobKind.INSTALL_ENGINE: "installing",
        }[self]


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
    question: Question | None = Field(
        default=None, description="Waits for an answer made by hand; see `POST …/answer`"
    )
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


class Lane(StrEnum):
    """What a job needs all to itself."""

    MACHINE = "machine"
    """Processor, memory, graphics card. The rule."""
    PERSON = "person"
    """Somebody who answers questions by hand. That may take days, and the machine is free."""


class _Journal(Model):
    jobs: tuple[Job, ...] = ()


def read_journal(journal: Path) -> list[Job]:
    """Return the jobs of the last run; whatever had not finished then never will."""
    try:
        return interrupted(list(_Journal.model_validate_json(journal.read_bytes()).jobs))
    except FileNotFoundError:
        return []
    except (OSError, ValidationError):
        log.warning("the list of past jobs could not be read and starts afresh")
        return []


def write_journal(journal: Path, jobs: list[Job]) -> None:
    """Store the jobs for the next run."""
    write_atomically(journal, _Journal(jobs=tuple(jobs)).model_dump_json(indent=2).encode())


def interrupted(jobs: list[Job]) -> list[Job]:
    """Mark the unfinished jobs as cut off."""
    lost = {
        "state": JobState.FAILED,
        "error": _INTERRUPTED,
        "interrupted": True,
        "finished_at": now(),
    }
    return [job if job.finished else job.model_copy(update=lost) for job in jobs]
