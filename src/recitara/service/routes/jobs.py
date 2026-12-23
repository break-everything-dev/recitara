"""Watching and cancelling jobs."""

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from recitara.contract.jobs import Job
from recitara.contract.requests import AnswerRequest
from recitara.project.jobs import JobRunner
from recitara.service.deps import EVENT_STREAM, LifeDep, RunnerDep, event, streamed
from recitara.service.life import Life

router = APIRouter(prefix="/jobs", tags=["jobs"])

_LOOK_EVERY_S = 0.2
_HEARTBEAT_EVERY = 25  # looks, i.e. 5 seconds


@router.get("")
def list_jobs(runner: RunnerDep, subject: str = "") -> list[Job]:
    """List recent jobs, newest first, optionally of one project or engine only."""
    return runner.all(subject)


@router.get("/{job_id}")
def get_job(runner: RunnerDep, job_id: str) -> Job:
    """Return the state of a job."""
    return runner.get(job_id)


@router.delete("/{job_id}")
def cancel_job(runner: RunnerDep, job_id: str) -> Job:
    """Ask a job to stop. A running one stops at its next step; finished work is kept."""
    return runner.cancel(job_id)


@router.post("/{job_id}/answer")
def answer_question(runner: RunnerDep, job_id: str, request: AnswerRequest) -> Job:
    """Hand in the answer to a job's `question`.

    If it cannot be used, the next question says why.
    """
    return runner.answer(job_id, request.text)


@router.get(
    "/{job_id}/events",
    response_class=StreamingResponse,
    responses=streamed("Job", "A `Job`, whenever it changes, until it is finished"),
)
async def watch_job(runner: RunnerDep, life: LifeDep, job_id: str) -> StreamingResponse:
    """Follow one job, starting with its current state."""
    runner.get(job_id)
    return StreamingResponse(_events(runner, life, job_id), **EVENT_STREAM)


async def _events(runner: JobRunner, life: Life, job_id: str) -> AsyncIterator[str]:
    shown: Job | None = None
    quiet = 0
    while (shown is None or not shown.finished) and not life.farewell:
        job = runner.get(job_id)
        if job != shown:
            yield event("job", job)
            shown, quiet = job, 0
            continue
        quiet += 1
        if quiet % _HEARTBEAT_EVERY == 0:
            yield ": still here\n\n"
        await asyncio.sleep(_LOOK_EVERY_S)
