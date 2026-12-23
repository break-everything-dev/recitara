"""Watching and cancelling jobs."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Header, Response
from fastapi.responses import StreamingResponse

from recitara.project.job import Job
from recitara.project.jobs import JobRunner
from recitara.server.deps import RunnerDep
from recitara.server.schemas import AnswerRequest

router = APIRouter(prefix="/jobs", tags=["jobs"])

_LOOK_EVERY_S = 0.2
_HEARTBEAT_EVERY = 75  # looks, i.e. 15 seconds; proxies hang up after 30 or more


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
    responses={
        200: {
            "content": {"text/event-stream": {"schema": {"$ref": "#/components/schemas/Job"}}},
            "description": "Each event's data is a `Job`, starting with the current state. "
            "The stream ends when the job does.",
        },
        204: {"description": "The final state was already delivered; do not reconnect"},
    },
)
async def watch_job(
    runner: RunnerDep, job_id: str, last_event_id: Annotated[str | None, Header()] = None
) -> Response:
    """Follow a job with an `EventSource`."""
    job = runner.get(job_id)
    if job.finished and last_event_id == job.state.value:
        # An EventSource reconnects whenever a stream ends, except after a 204.
        return Response(status_code=204)
    return StreamingResponse(
        _events(runner, job_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


async def _events(runner: JobRunner, job_id: str) -> AsyncIterator[str]:
    shown: Job | None = None
    quiet = 0
    while shown is None or not shown.finished:
        job = runner.get(job_id)
        if job != shown:
            yield f"id: {job.state.value}\ndata: {job.model_dump_json()}\n\n"
            shown, quiet = job, 0
            continue
        quiet += 1
        if quiet % _HEARTBEAT_EVERY == 0:
            yield ": still here\n\n"
        await asyncio.sleep(_LOOK_EVERY_S)
