"""Who says what, chapter by chapter."""

from fastapi import APIRouter, Response

from recitara.contract.errors import InvalidChangeError
from recitara.contract.requests import CuePatch, CueRequest, ScenePatch, SegmentPatch
from recitara.domain.script import ChapterScript, Scene, Segment, SoundCue
from recitara.project.listening import to_wav
from recitara.service.deps import ChapterIndex, IfMatch, StudioDep, media, tag, wav

router = APIRouter(prefix="/projects/{project_id}/script/{n}", tags=["script"])


@router.get("")
def get_script(
    studio: StudioDep, response: Response, project_id: str, index: ChapterIndex
) -> ChapterScript:
    """Return the script of a chapter. Its `ETag` goes for every change below."""
    script = studio.scripts.get(project_id, index)
    tag(response, script)
    return script


@router.put("")
def replace_script(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    script: ChapterScript,
    expected: IfMatch,
) -> ChapterScript:
    """Store an edited script. Refused unless every word is still spoken exactly once."""
    if script.chapter != index:
        raise InvalidChangeError(f"This script is for chapter {script.chapter + 1}.")
    stored = studio.scripts.replace(project_id, script, expected=expected)
    tag(response, stored)
    return stored


@router.patch("/segments/{segment}")
def update_segment(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    segment: str,
    patch: SegmentPatch,
    expected: IfMatch,
) -> Segment:
    """Give a line to somebody else, or direct it differently."""
    edited = studio.scripts.update_segment(
        project_id,
        index,
        segment,
        speaker=patch.speaker,
        delivery=patch.delivery,
        expected=expected,
    )
    tag(response, edited.script)
    return edited.part


@router.post("/segments/{segment}/retake")
def retake_segment(
    studio: StudioDep, response: Response, project_id: str, index: ChapterIndex, segment: str
) -> Segment:
    """Mark a line to be recorded afresh. Rendering the chapter then records only that line."""
    edited = studio.scripts.retake(project_id, index, segment)
    tag(response, edited.script)
    return edited.part


@router.post("/cues", status_code=201)
def add_cue(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    request: CueRequest,
    expected: IfMatch,
) -> SoundCue:
    """Have a sound at a place in the text. `/api/sounds/preview` lets people hear it first."""
    edited = studio.sounds.add_cue(
        project_id,
        index,
        at=request.at,
        until=request.until,
        sound=request.sound,
        level=request.level,
        expected=expected,
    )
    tag(response, edited.script)
    return edited.part


@router.patch("/cues/{cue}")
def update_cue(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    cue: str,
    patch: CuePatch,
    expected: IfMatch,
) -> SoundCue:
    """Change a sound or its level."""
    changes = patch.model_dump(exclude_unset=True)
    if changes.get("sound") is None:
        changes.pop("sound", None)
    edited = studio.sounds.update_cue(project_id, index, cue, changes, expected=expected)
    tag(response, edited.script)
    return edited.part


@router.delete("/cues/{cue}", status_code=204)
def remove_cue(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    cue: str,
    expected: IfMatch,
) -> None:
    """Take a sound out. A new analysis does not bring it back."""
    tag(response, studio.sounds.remove_cue(project_id, index, cue, expected=expected))


@router.patch("/scenes/{scene}")
def update_scene(
    studio: StudioDep,
    response: Response,
    project_id: str,
    index: ChapterIndex,
    scene: str,
    patch: ScenePatch,
    expected: IfMatch,
) -> Scene:
    """Change where a scene takes place and what is heard throughout it."""
    changes = patch.model_dump(exclude_none=True)
    edited = studio.sounds.update_scene(project_id, index, scene, changes, expected=expected)
    tag(response, edited.script)
    return edited.part


@router.post("/segments/{segment}/preview", response_class=Response, responses=media("audio/wav"))
def preview_segment(
    studio: StudioDep, project_id: str, index: ChapterIndex, segment: str
) -> Response:
    """Hear one line as it will sound in the chapter, without ambience."""
    return wav(to_wav(studio.listening.preview(project_id, index, segment)))
