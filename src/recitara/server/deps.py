"""What the routes share."""

from typing import Annotated, Any

from fastapi import Depends, Path, Request, Response

from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio


def _studio(request: Request) -> Studio:
    studio: Studio = request.app.state.studio
    return studio


def _runner(request: Request) -> JobRunner:
    runner: JobRunner = request.app.state.runner
    return runner


StudioDep = Annotated[Studio, Depends(_studio)]
RunnerDep = Annotated[JobRunner, Depends(_runner)]
ChapterIndex = Annotated[
    int, Path(ge=0, description="The chapter's `index`, counting from 0", alias="n")
]


def media(*types: str) -> dict[int | str, dict[str, Any]]:
    """Describe a binary answer for the OpenAPI document."""
    schema = {"schema": {"type": "string", "format": "binary"}}
    return {200: {"content": dict.fromkeys(types, schema), "description": "The file"}}


def wav(data: bytes) -> Response:
    """Answer with sound that is never cached: the same question may sound different later."""
    return Response(data, media_type="audio/wav", headers={"Cache-Control": "no-store"})
