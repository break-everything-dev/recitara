"""Puts the web server together."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from starlette.middleware import Middleware

from recitara import __version__
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.server.errors import ErrorMessage, add_error_handlers
from recitara.server.limits import UPLOAD_LIMIT, BodyLimit
from recitara.server.openapi import describe
from recitara.server.routes import cast, jobs, production, projects, script, services
from recitara.server.security import Gatekeeper
from recitara.server.spa import STATIC_DIR, add_web_app


def create_app(
    studio: Studio | None = None,
    runner: JobRunner | None = None,
    *,
    token: str | None = None,
    static_dir: Path = STATIC_DIR,
    upload_limit: int = UPLOAD_LIMIT,
) -> FastAPI:
    """Return the application. It closes ``studio`` and ``runner`` when it shuts down.

    ``token`` is needed as soon as other machines can reach the server.
    """
    studio = studio or Studio()
    runner = runner or JobRunner(on_quiet=studio.release_unused)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        runner.close()
        studio.close()

    app = FastAPI(
        title="Recitara",
        version=__version__,
        description="Turns books into full-cast audiobooks, word for word.",
        lifespan=lifespan,
        docs_url=None,  # The interactive pages load scripts from elsewhere.
        redoc_url=None,
        generate_unique_id_function=_operation_id,
        middleware=[
            Middleware(Gatekeeper, token=token),
            Middleware(BodyLimit, upload_limit=upload_limit),
        ],
    )
    app.state.studio = studio
    app.state.runner = runner
    add_error_handlers(app)

    failure: dict[int | str, dict[str, Any]] = {
        "4XX": {"model": ErrorMessage, "description": "Something for the user to correct"}
    }
    api = APIRouter(prefix="/api", responses=failure)
    for module in (services, projects, cast, script, production, jobs):
        api.include_router(module.router)
    app.include_router(api)
    add_web_app(app, static_dir)
    app.openapi = lambda: describe(app)  # type: ignore[method-assign]
    return app


def _operation_id(route: APIRoute) -> str:
    return route.name
