"""Who says what, chapter by chapter."""

from fastapi import APIRouter, Response

from recitara.domain.script import ChapterScript, Segment
from recitara.project.errors import InvalidChangeError
from recitara.project.listening import to_wav
from recitara.server.deps import ChapterIndex, StudioDep, media, wav
from recitara.server.schemas import SegmentPatch

router = APIRouter(prefix="/projects/{project_id}/script/{n}", tags=["script"])


@router.get("")
def get_script(studio: StudioDep, project_id: str, index: ChapterIndex) -> ChapterScript:
    """Return the script of a chapter."""
    return studio.scripts.get(project_id, index)


@router.put("")
def replace_script(
    studio: StudioDep, project_id: str, index: ChapterIndex, script: ChapterScript
) -> ChapterScript:
    """Store an edited script. Refused unless every word is still spoken exactly once."""
    if script.chapter != index:
        raise InvalidChangeError(f"This script is for chapter {script.chapter + 1}.")
    return studio.scripts.replace(project_id, script)


@router.patch("/segments/{segment}")
def update_segment(
    studio: StudioDep, project_id: str, index: ChapterIndex, segment: str, patch: SegmentPatch
) -> Segment:
    """Give a line to somebody else, or direct it differently."""
    return studio.scripts.update_segment(
        project_id, index, segment, speaker=patch.speaker, delivery=patch.delivery
    )


@router.post("/segments/{segment}/retake")
def retake_segment(
    studio: StudioDep, project_id: str, index: ChapterIndex, segment: str
) -> Segment:
    """Mark a line to be recorded afresh. Rendering the chapter then records only that line."""
    return studio.scripts.retake(project_id, index, segment)


@router.post("/segments/{segment}/preview", response_class=Response, responses=media("audio/wav"))
def preview_segment(
    studio: StudioDep, project_id: str, index: ChapterIndex, segment: str
) -> Response:
    """Hear one line as it will sound in the chapter, without ambience."""
    return wav(to_wav(studio.listening.preview(project_id, index, segment)))
