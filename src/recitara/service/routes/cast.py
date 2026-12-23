"""The character dictionary of a project."""

from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Response

from recitara.contract.casts import MergeReport
from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.projects import LocalFile
from recitara.contract.requests import (
    AuditionRequest,
    FileRequest,
    ImportFromRequest,
    MergeRequest,
    NewCharacterRequest,
)
from recitara.domain.cast import Cast, Character
from recitara.project.casts import require_character
from recitara.project.listening import to_wav
from recitara.service.deps import IfMatch, StudioDep, local_file, media, tag, wav

router = APIRouter(prefix="/projects/{project_id}/cast", tags=["cast"])


@router.get("")
def get_cast(studio: StudioDep, response: Response, project_id: str) -> Cast:
    """Return the cast. Its `ETag` goes for changes to the cast and to every character."""
    cast = studio.casts.get(project_id)
    tag(response, cast)
    return cast


@router.put("")
def replace_cast(
    studio: StudioDep, response: Response, project_id: str, cast: Cast, expected: IfMatch
) -> Cast:
    """Store an edited cast. What differs from the stored one counts as decided by the user."""
    stored = studio.casts.replace(project_id, cast, expected=expected)
    tag(response, stored)
    return stored


@router.post("", status_code=201)
def add_character(
    studio: StudioDep, response: Response, project_id: str, request: NewCharacterRequest
) -> Character:
    """Add somebody whom the reading missed, with a voice and, if named, their first line.

    They count as decided by the user: a new analysis keeps them.
    """
    added = studio.newcomers.add(project_id, request)
    tag(response, added)
    return added


@router.post("/merge")
def merge_characters(studio: StudioDep, project_id: str, request: MergeRequest) -> Cast:
    """Join two entries that are the same person; the lines go to the one that is kept."""
    return studio.casts.merge(project_id, keep=request.keep, absorb=request.absorb)


@router.post("/export")
def export_cast(studio: StudioDep, project_id: str, request: FileRequest) -> LocalFile:
    """Write the cast to a file for use in another book."""
    return local_file(studio.casts.export(project_id, Path(request.path)))


@router.post("/import")
def import_cast(studio: StudioDep, project_id: str, request: FileRequest) -> MergeReport:
    """Bring in the cast of another book from a file, before or after the analysis."""
    file = Path(request.path)
    if file.suffix.lower() not in {".zip", ".json"}:
        raise InvalidChangeError("A cast is a .cast.zip or a cast.json file.")
    if not file.is_file():
        raise NotFoundError(f"There is no file {file}.")
    return studio.casts.import_file(project_id, file)


@router.post("/import-from")
def import_cast_from(studio: StudioDep, project_id: str, request: ImportFromRequest) -> MergeReport:
    """Bring in the cast of another book in the library."""
    return studio.casts.import_project(project_id, request.project_id)


@router.get("/{character}")
def get_character(
    studio: StudioDep, response: Response, project_id: str, character: str
) -> Character:
    """Return one character."""
    entry = require_character(studio.casts.get(project_id), character)
    tag(response, entry)
    return entry


@router.put("/{character}")
def replace_character(
    studio: StudioDep,
    response: Response,
    project_id: str,
    character: str,
    entry: Character,
    expected: IfMatch,
) -> Character:
    """Store one edited character.

    Choosing a voice locks it. Changing the description of a voice that is not locked casts
    a new one at once.
    """
    if entry.id != character:
        raise InvalidChangeError("The id of a character cannot be changed.")
    stored = studio.casts.replace_character(project_id, entry, expected=expected)
    tag(response, stored)
    return stored


@router.post("/{character}/recast")
def recast_character(
    studio: StudioDep, response: Response, project_id: str, character: str
) -> Character:
    """Choose another voice that fits the same description."""
    recast = studio.casts.recast(project_id, character)
    tag(response, recast)
    return recast


@router.post("/{character}/audition", response_class=Response, responses=media("audio/wav"))
def audition_character(
    studio: StudioDep, project_id: str, character: str, request: AuditionRequest | None = None
) -> Response:
    """Hear a character say something. `X-Recitara-Text` holds the words, percent-encoded."""
    request = request or AuditionRequest()
    audition = studio.listening.audition(
        project_id,
        character,
        text=request.text,
        phase=request.phase,
        delivery=request.delivery,
    )
    answer = wav(to_wav(audition.clip))
    answer.headers["X-Recitara-Text"] = quote(audition.text)
    return answer
