"""How the list of jobs survives a restart."""

import logging
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from recitara.contract.jobs import Job, JobState
from recitara.domain.base import Model
from recitara.paths import home_dir
from recitara.project.files import write_atomically

log = logging.getLogger(__name__)

_INTERRUPTED = "Recitara was closed while this was running. Start it again: finished work is kept."


def journal_file() -> Path:
    """Where the service of this data folder keeps its list."""
    return home_dir() / "jobs.json"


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
        "finished_at": datetime.now(UTC),
    }
    return [job if job.finished else job.model_copy(update=lost) for job in jobs]
