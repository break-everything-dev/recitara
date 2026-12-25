"""The service itself: is it there, what is new, and good night."""

import asyncio
import os
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from recitara import __version__
from recitara.contract.checkup import Finding
from recitara.contract.errors import BusyError
from recitara.contract.events import Farewell
from recitara.contract.requests import QuitRequest
from recitara.contract.services import Health
from recitara.project import ffmpeg
from recitara.service.deps import EVENT_STREAM, LifeDep, RunnerDep, StudioDep, event, streamed
from recitara.service.life import Life
from recitara.service.news import Watch

router = APIRouter(tags=["service"])

_LOOK_EVERY_S = 0.2
_HEARTBEAT_EVERY = 25  # looks, i.e. 5 seconds; a client that hears nothing for longer worries


@router.get("/health")
def get_health() -> Health:
    """Say which version is running and whether ffmpeg was found."""
    advice = ffmpeg.missing()
    return Health(version=__version__, pid=os.getpid(), ffmpeg=not advice, ffmpeg_help=advice)


@router.get("/checkup")
def get_checkup(studio: StudioDep, ask: bool = False) -> list[Finding]:
    """Look whether everything is in place, from the engines to the space on the disk.

    A language model on the internet is contacted only with `ask`; one on this computer always is.
    """
    return studio.checkup.examine(ask=ask)


@router.post("/quit", status_code=202)
def quit_service(runner: RunnerDep, life: LifeDep, request: QuitRequest | None = None) -> None:
    """End the service. Refused while there is work, unless told to stop that, too."""
    unfinished = runner.unfinished()
    if unfinished and not (request and request.stop_work):
        job = unfinished[0]
        others = f" and {len(unfinished) - 1} more to do" if len(unfinished) > 1 else ""
        raise BusyError(f"Recitara is still {job.kind.words} “{job.subject}”{others}.")
    life.end("The background service was told to stop.")


@router.get(
    "/events",
    response_class=StreamingResponse,
    responses=streamed("News", "`News`, starting with everything; `Farewell` as `farewell`"),
)
async def watch_everything(
    studio: StudioDep, runner: RunnerDep, life: LifeDep
) -> StreamingResponse:
    """Follow all jobs and projects. While somebody does, the service does not end by itself."""
    return StreamingResponse(_news(Watch(runner, studio.store), life), **EVENT_STREAM)


async def _news(watch: Watch, life: Life) -> AsyncIterator[str]:
    yield event("news", watch.everything())
    quiet = 0
    while not life.farewell:
        await asyncio.sleep(_LOOK_EVERY_S)
        if news := watch.changes():
            yield event("news", news)
            quiet = 0
            continue
        quiet += 1
        if quiet % _HEARTBEAT_EVERY == 0:
            yield ": still here\n\n"
    yield event("farewell", Farewell(reason=life.farewell))
