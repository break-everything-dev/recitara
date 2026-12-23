"""Editing who says what, and how."""

from collections import Counter
from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Generic, TypeVar

from recitara.contract.errors import InvalidChangeError, NotFoundError, NotReadyError
from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID, Cast
from recitara.domain.delivery import Delivery
from recitara.domain.evidence import Basis
from recitara.domain.script import ChapterScript, CoverageError, Segment, verify_coverage
from recitara.project.casts import require_cast
from recitara.project.decisions import decided_script
from recitara.project.folder import Project
from recitara.project.versions import Expected, require_unchanged
from recitara.project.workspace import Workspace

PartT = TypeVar("PartT")
Change = Callable[[Chapter, ChapterScript], ChapterScript]


@dataclass(frozen=True, slots=True)
class Edited(Generic[PartT]):
    """The part of a script that was changed, and the whole script as it is now."""

    part: PartT
    script: ChapterScript


class Scripts:
    """Use cases around the script."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def get(self, project_id: str, chapter: int) -> ChapterScript:
        """Return a chapter's script."""
        return require_script(self._ws.store.open(project_id), chapter)

    def replace(
        self, project_id: str, script: ChapterScript, *, expected: Expected = None
    ) -> ChapterScript:
        """Store a whole edited script, if it still speaks every word exactly once.

        What differs from the stored one counts as decided by the user.
        """

        def change(_: Chapter, before: ChapterScript) -> ChapterScript:
            return decided_script(before, script)

        return edit_script(self._ws.store.open(project_id), script.chapter, change, expected)

    def update_segment(
        self,
        project_id: str,
        chapter: int,
        segment_id: str,
        *,
        speaker: str | None = None,
        delivery: Delivery | None = None,
        expected: Expected = None,
    ) -> Edited[Segment]:
        """Give one line to somebody else, or direct it differently."""
        decided: dict[str, object] = {}
        if speaker is not None:
            decided |= {"speaker": speaker, "speaker_basis": Basis.USER, "speaker_confidence": 1.0}
        if delivery is not None:
            decided["delivery"] = delivery.model_copy(update={"basis": Basis.USER, "evidence": ()})
        return self._change_segment(
            project_id, chapter, segment_id, lambda s: s.model_copy(update=decided), expected
        )

    def retake(
        self, project_id: str, chapter: int, segment_id: str, *, expected: Expected = None
    ) -> Edited[Segment]:
        """Ask for one line to be recorded afresh; the next render does it, and only it."""
        return self._change_segment(
            project_id,
            chapter,
            segment_id,
            lambda s: s.model_copy(update={"take": s.take + 1}),
            expected,
        )

    def _change_segment(
        self,
        project_id: str,
        chapter: int,
        segment_id: str,
        change: Callable[[Segment], Segment],
        expected: Expected,
    ) -> Edited[Segment]:
        def swap(_: Chapter, script: ChapterScript) -> ChapterScript:
            changed = change(require_segment(script, segment_id))
            segments = tuple(changed if s.id == segment_id else s for s in script.segments)
            return script.model_copy(update={"segments": segments})

        script = edit_script(self._ws.store.open(project_id), chapter, swap, expected)
        return Edited(require_segment(script, segment_id), script)


def edit_script(
    project: Project,
    chapter: int,
    change: Change,
    expected: Expected,
) -> ChapterScript:
    """Read, change, check and store a script while nobody else can."""
    page = project.chapter(chapter)
    with project.changing() as changes:
        script = require_script(project, chapter)
        require_unchanged(f"The script of chapter {chapter + 1}", expected, script)
        cast = require_cast(project)
        edited = checked(page, change(page, script), {c.id for c in cast.characters})
        project.save_script(edited)
        # The cast says how much everybody has to say, but not of chapters that are left out.
        if chapter not in changes.manifest.excluded:
            recounted = _recounted(cast, script, edited)
            if recounted != cast:
                project.save_cast(recounted)
    return edited


def _recounted(cast: Cast, before: ChapterScript, after: ChapterScript) -> Cast:
    """Return the cast after some lines have found another speaker."""
    lines = Counter(segment.speaker for segment in after.segments)
    lines.subtract(segment.speaker for segment in before.segments)
    for character in cast.characters:
        if lines[character.id]:
            count = max(0, character.line_count + lines[character.id])
            cast = cast.replace(character.model_copy(update={"line_count": count}))
    return cast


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
    for segment in script.segments:
        inside = [p for p in chapter.paragraphs if p.index == segment.paragraph]
        if not any(p.start <= segment.start and segment.end <= p.end for p in inside):
            raise InvalidChangeError(f"Line “{segment.id}” does not keep to its paragraph.")
    ids = [segment.id for segment in script.segments]
    if len(set(ids)) < len(ids):
        raise InvalidChangeError("Two lines have the same id.")
    cues = [cue.id for cue in script.cues]
    if len(set(cues)) < len(cues):
        raise InvalidChangeError("Two sounds have the same id.")
    strangers = {s.speaker for s in script.segments} - {*characters, NARRATOR_ID, UNKNOWN_ID}
    if strangers:
        raise InvalidChangeError(f"There is no character “{min(strangers)}” in the cast.")
    return script
