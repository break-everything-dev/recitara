"""What the routes share."""

from datetime import UTC, datetime
from pathlib import Path as FilePath
from typing import Annotated, Any

from fastapi import Depends, Header, Path, Request, Response

from recitara.contract.errors import InvalidChangeError
from recitara.contract.projects import LocalFile
from recitara.contract.versions import version_of
from recitara.domain.base import Model
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.project.versions import Expected
from recitara.service.life import Life


def _studio(request: Request) -> Studio:
    studio: Studio = request.app.state.studio
    return studio


def _runner(request: Request) -> JobRunner:
    runner: JobRunner = request.app.state.runner
    return runner


def _life(request: Request) -> Life:
    life: Life = request.app.state.life
    return life


def _expected(if_match: Annotated[str | None, Header()] = None) -> Expected:
    """Read the versions a change is based on from ``If-Match``."""
    if if_match is None:
        return None
    return {tag.strip().removeprefix("W/").strip('"') for tag in if_match.split(",")}


StudioDep = Annotated[Studio, Depends(_studio)]
RunnerDep = Annotated[JobRunner, Depends(_runner)]
LifeDep = Annotated[Life, Depends(_life)]
IfMatch = Annotated[Expected, Depends(_expected)]
ChapterIndex = Annotated[
    int, Path(ge=0, description="The chapter's `index`, counting from 0", alias="n")
]


def tag(response: Response, value: Model) -> None:
    """Name the version of an answer, to be sent back as ``If-Match`` with a change."""
    response.headers["ETag"] = f'"{version_of(value)}"'


def local_file(path: FilePath) -> LocalFile:
    """Say where a file is, instead of sending it to somebody on the same computer."""
    changed = datetime.fromtimestamp(path.stat().st_mtime, UTC)
    return LocalFile(path=str(path), changed_at=changed)


def usable_folder(path: str) -> FilePath | None:
    """Create a folder to write to early, so that a mistake shows before hours of work."""
    if not path:
        return None
    folder = FilePath(path)
    if not folder.is_absolute():
        raise InvalidChangeError("The service needs whole paths, starting at the root.")
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        told = f"The folder {folder} cannot be used: {error.strerror}."
        raise InvalidChangeError(told) from error
    return folder


# --- Sound -------------------------------------------------------------------------------


def media(*types: str) -> dict[int | str, dict[str, Any]]:
    """Describe a binary answer for the OpenAPI document."""
    schema = {"schema": {"type": "string", "format": "binary"}}
    return {200: {"content": dict.fromkeys(types, schema), "description": "The sound"}}


def wav(data: bytes) -> Response:
    """Answer with sound."""
    return Response(data, media_type="audio/wav")


# --- Events ------------------------------------------------------------------------------

EVENT_STREAM: dict[str, Any] = {
    "media_type": "text/event-stream",
    "headers": {"Cache-Control": "no-store"},
}


def event(name: str, value: Model) -> str:
    """Write one server-sent event."""
    return f"event: {name}\ndata: {value.model_dump_json()}\n\n"


def streamed(model: str, description: str) -> dict[int | str, dict[str, Any]]:
    """Describe an event stream for the OpenAPI document."""
    schema = {"schema": {"$ref": f"#/components/schemas/{model}"}}
    return {200: {"content": {"text/event-stream": schema}, "description": description}}
