"""Editing who says what, and how."""

from collections.abc import Collection

from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID
from recitara.domain.delivery import Delivery
from recitara.domain.evidence import Basis
from recitara.domain.script import ChapterScript, CoverageError, Segment, verify_coverage
from recitara.project.casts import require_cast
from recitara.project.errors import InvalidChangeError, NotFoundError, NotReadyError
from recitara.project.folder import Project
from recitara.project.workspace import Workspace


class Scripts:
    """Use cases around the script."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def get(self, project_id: str, chapter: int) -> ChapterScript:
        """Return a chapter's script."""
        return require_script(self._ws.store.open(project_id), chapter)

    def replace(self, project_id: str, script: ChapterScript) -> ChapterScript:
        """Store a whole edited script, if it still speaks every word exactly once."""
        project = self._ws.store.open(project_id)
        chapter = project.chapter(script.chapter)
        with project.changing():
            known = {c.id for c in require_cast(project).characters}
            project.save_script(checked(chapter, script, known))
        return script

    def update_segment(
        self,
        project_id: str,
        chapter: int,
        segment_id: str,
        *,
        speaker: str | None = None,
        delivery: Delivery | None = None,
    ) -> Segment:
        """Give one line to somebody else, or direct it differently."""
        project = self._ws.store.open(project_id)
        page = project.chapter(chapter)
        decided: dict[str, object] = {}
        if speaker is not None:
            decided |= {"speaker": speaker, "speaker_basis": Basis.USER, "speaker_confidence": 1.0}
        if delivery is not None:
            decided["delivery"] = delivery.model_copy(update={"basis": Basis.USER, "evidence": ()})
        with project.changing():
            script = require_script(project, chapter)
            segment = require_segment(script, segment_id).model_copy(update=decided)
            segments = tuple(segment if s.id == segment_id else s for s in script.segments)
            known = {c.id for c in require_cast(project).characters}
            edited = script.model_copy(update={"segments": segments})
            project.save_script(checked(page, edited, known))
        return segment

    def retake(self, project_id: str, chapter: int, segment_id: str) -> Segment:
        """Ask for one line to be recorded afresh; the next render does it, and only it."""
        project = self._ws.store.open(project_id)
        with project.changing():
            script = require_script(project, chapter)
            before = require_segment(script, segment_id)
            again = before.model_copy(update={"take": before.take + 1})
            segments = tuple(again if s.id == segment_id else s for s in script.segments)
            project.save_script(script.model_copy(update={"segments": segments}))
        return again


def require_script(project: Project, chapter: int) -> ChapterScript:
    """Return a script or say what has to happen first."""
    project.chapter(chapter)
    script = project.script(chapter)
    if script is None:
        raise NotReadyError(f"Chapter {chapter + 1} has not been analysed yet.")
    return script


def require_segment(script: ChapterScript, segment_id: str) -> Segment:
    """Return a segment or say that there is none."""
    found = next((s for s in script.segments if s.id == segment_id), None)
    if found is None:
        raise NotFoundError(f"There is no line “{segment_id}” in chapter {script.chapter + 1}.")
    return found


def checked(chapter: Chapter, script: ChapterScript, characters: Collection[str]) -> ChapterScript:
    """Return the script if it can be performed; every script passes here before it is saved."""
    try:
        verify_coverage(chapter, script)
    except CoverageError as error:
        raise InvalidChangeError(
            f"Chapter {chapter.index + 1} would no longer be read word for word: {error}."
        ) from error
    ids = [segment.id for segment in script.segments]
    if len(set(ids)) < len(ids):
        raise InvalidChangeError("Two lines have the same id.")
    strangers = {s.speaker for s in script.segments} - {*characters, NARRATOR_ID, UNKNOWN_ID}
    if strangers:
        raise InvalidChangeError(f"There is no character “{min(strangers)}” in the cast.")
    return script


def keep_decisions(old: ChapterScript, new: ChapterScript) -> ChapterScript:
    """Carry what the user decided over to a script from a new analysis.

    Lines are matched by the exact text they cover, not by id.
    """
    before = {(s.start, s.end): s for s in old.segments}

    def decided(segment: Segment) -> Segment:
        twin = before.get((segment.start, segment.end))
        if twin is None:
            return segment
        kept: dict[str, object] = {}
        if twin.speaker_basis is Basis.USER:
            kept |= twin.model_dump(include={"speaker", "speaker_basis", "speaker_confidence"})
        if twin.delivery.basis is Basis.USER:
            kept["delivery"] = twin.delivery
        kept["take"] = twin.take
        return segment.model_copy(update=kept)

    own_cues = [cue for cue in old.cues if cue.basis is Basis.USER]
    own_ids = {cue.id for cue in own_cues}
    cues = [*own_cues, *(cue for cue in new.cues if cue.id not in own_ids)]
    return new.model_copy(
        update={
            "segments": tuple(decided(s) for s in new.segments),
            "cues": tuple(sorted(cues, key=lambda cue: cue.at)),
        }
    )
