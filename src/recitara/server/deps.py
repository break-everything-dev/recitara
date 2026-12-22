"""What the routes share."""

from typing import Annotated, Any

from fastapi import Depends, Header, Path, Request, Response

from recitara.domain.base import Model
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.project.versions import Expected, version_of


def _studio(request: Request) -> Studio:
    studio: Studio = request.app.state.studio
    return studio


def _runner(request: Request) -> JobRunner:
    runner: JobRunner = request.app.state.runner
    return runner


def _expected(if_match: Annotated[str | None, Header()] = None) -> Expected:
    """Read the versions a change is based on from ``If-Match``."""
    if if_match is None:
        return None
    return {tag.strip().removeprefix("W/").strip('"') for tag in if_match.split(",")}


StudioDep = Annotated[Studio, Depends(_studio)]
IfMatch = Annotated[Expected, Depends(_expected)]
RunnerDep = Annotated[JobRunner, Depends(_runner)]
ChapterIndex = Annotated[
    int, Path(ge=0, description="The chapter's `index`, counting from 0", alias="n")
]


def tag(response: Response, value: Model) -> None:
    """Name the version of an answer, to be sent back as ``If-Match`` with a change."""
    response.headers["ETag"] = f'"{version_of(value)}"'


def media(*types: str) -> dict[int | str, dict[str, Any]]:
    """Describe a binary answer for the OpenAPI document."""
    schema = {"schema": {"type": "string", "format": "binary"}}
    return {200: {"content": dict.fromkeys(types, schema), "description": "The file"}}


def wav(data: bytes) -> Response:
    """Answer with sound that is never cached: the same question may sound different later."""
    return Response(data, media_type="audio/wav", headers={"Cache-Control": "no-store"})
