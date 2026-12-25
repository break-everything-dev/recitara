"""Puts the service together."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from starlette.middleware import Middleware

from recitara import __version__
from recitara.contract.errors import ErrorMessage
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.service.errors import add_error_handlers
from recitara.service.life import IDLE_S, Life, Reception
from recitara.service.routes import (
    cast,
    jobs,
    production,
    projects,
    script,
    service,
    services,
    trash,
    words,
)
from recitara.service.security import Gatekeeper


def create_app(
    studio: Studio,
    runner: JobRunner,
    *,
    token: str,
    idle_s: float = IDLE_S,
    on_end: Callable[[], None] = lambda: None,
) -> FastAPI:
    """Return the application. It closes ``studio`` and ``runner`` when it shuts down.

    Nobody gets in without ``token``. ``on_end`` is called when it is time to shut down:
    somebody asked for it, or nobody has needed anything for ``idle_s``.
    """
    app = make_routes(token)
    equip(app, studio, runner, Life(runner, idle_s=idle_s, on_end=on_end))
    return app


def equip(app: FastAPI, studio: Studio, runner: JobRunner, life: Life) -> None:
    """Say what the routes work with. Not while the application is running."""
    app.state.studio = studio
    app.state.runner = runner
    app.state.life = life


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    watching = asyncio.create_task(app.state.life.watch())
    yield
    watching.cancel()
    app.state.runner.close()
    app.state.studio.close()


def make_routes(token: str) -> FastAPI:
    """Return the application without anything to work with yet; ``equip`` adds that.

    Apart from ``create_app``, because this is what takes the time.
    """
    app = FastAPI(
        title="Recitara",
        version=__version__,
        description="Turns books into full-cast audiobooks, word for word.",
        lifespan=_lifespan,
        docs_url=None,  # The interactive pages load scripts from elsewhere.
        redoc_url=None,
        generate_unique_id_function=_operation_id,
        middleware=[Middleware(Gatekeeper, token=token), Middleware(Reception)],
    )
    add_error_handlers(app)

    failure: dict[int | str, dict[str, Any]] = {
        "4XX": {"model": ErrorMessage, "description": "Something for the user to correct"}
    }
    api = APIRouter(prefix="/api", responses=failure)
    for module in (service, services, projects, trash, cast, words, script, production, jobs):
        api.include_router(module.router)
    app.include_router(api)
    return app


def _operation_id(route: APIRoute) -> str:
    return route.name
