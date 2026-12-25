"""What was done, what is being done, and how the background service is."""

from collections.abc import Sequence
from typing import Any

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.services import Health
from recitara.contract.wording.format import count, moment
from recitara.desktop.model.job_progress import describe_job, headline

NO_SERVICE = "It is not running. It starts by itself as soon as there is something to do."

_WAS = {
    JobKind.ANALYSE: "Read “{}”",
    JobKind.RENDER: "Recorded “{}”",
    JobKind.EXPORT: "Wrote the files of “{}”",
    JobKind.MAKE: "Made “{}”",
    JobKind.INSTALL_ENGINE: "Installed {}",
    JobKind.DOWNLOAD: "Downloaded {}",
}


def describe_past(job: Job, title: str) -> dict[str, Any]:
    """Say what a finished job did: ``heading``, ``when``, ``text``, and whether it ``failed``."""
    succeeded = job.state is JobState.SUCCEEDED
    text = job.result.summary if succeeded and job.result else describe_job(job)
    return {
        "job": job.id,
        "heading": _WAS[job.kind].format(title) if succeeded else headline(job, title),
        "when": moment(job.finished_at) if job.finished_at else "",
        "text": text,
        "failed": job.state is JobState.FAILED,
    }


def past(jobs: Sequence[Job]) -> list[Job]:
    """Return what is over, the latest first."""
    done = [job for job in jobs if job.finished and job.finished_at]
    return sorted(done, key=lambda job: job.finished_at or job.created_at, reverse=True)


def describe_service(health: Health | None, active: int) -> str:
    """Say whether the background service runs, and whether it has anything to do."""
    if health is None:
        return NO_SERVICE
    busy = f"{count(active, 'thing')} to do" if active else "nothing to do at the moment"
    return f"It is running, version {health.version}, process {health.pid}, with {busy}."


def before_ending(work: Sequence[str]) -> str:
    """Say what ending the service stops."""
    return (
        f"This stops: {', '.join(work)}. What is finished is kept, and you can go on later. The "
        "window stays open, and the service starts again as soon as it is needed."
    )
