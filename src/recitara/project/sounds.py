"""Editing what is heard around the voices."""

from collections.abc import Iterable, Mapping
from itertools import count

from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.domain.book import Chapter
from recitara.domain.evidence import Basis
from recitara.domain.script import ChapterScript, Scene, SoundCue
from recitara.project.decisions import decided_scene
from recitara.project.scripts import Change, Edited, edit_script
from recitara.project.versions import Expected
from recitara.project.workspace import Workspace


class Sounds:
    """Use cases around scenes, backgrounds and single sounds."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def add_cue(
        self,
        project_id: str,
        chapter: int,
        *,
        at: int,
        until: int,
        sound: str,
        level: float | None = None,
        expected: Expected = None,
    ) -> Edited[SoundCue]:
        """Have a sound at a place in the text, given as offsets."""
        added: list[SoundCue] = []

        def add(page: Chapter, script: ChapterScript) -> ChapterScript:
            if not at <= until <= len(page.text):
                raise InvalidChangeError("This place is not in the chapter.")
            taken = {cue.id for cue in script.cues}
            ids = (f"c{chapter}-own{number}" for number in count(1))
            cue = SoundCue(
                id=next(name for name in ids if name not in taken),
                at=at,
                until=until,
                sound=_named(sound),
                level=level,
                basis=Basis.USER,
            )
            added.append(cue)
            return _with_cues(script, [*script.cues, cue])

        script = self._edit(project_id, chapter, add, expected)
        return Edited(added[0], script)

    def update_cue(
        self,
        project_id: str,
        chapter: int,
        cue_id: str,
        changes: Mapping[str, object],
        *,
        expected: Expected = None,
    ) -> Edited[SoundCue]:
        """Change the sound or its level; a level of ``None`` means the usual one."""

        def change(_: Chapter, script: ChapterScript) -> ChapterScript:
            before = _require_cue(script, cue_id)
            mine = {"basis": Basis.USER, "reason": "", "evidence": ()}
            cue = SoundCue.model_validate({**before.model_dump(), **changes, **mine})
            _named(cue.sound)
            return _with_cues(script, [cue if c.id == cue_id else c for c in script.cues])

        script = self._edit(project_id, chapter, change, expected)
        return Edited(_require_cue(script, cue_id), script)

    def remove_cue(
        self, project_id: str, chapter: int, cue_id: str, *, expected: Expected = None
    ) -> ChapterScript:
        """Take a sound out for good."""

        def remove(_: Chapter, script: ChapterScript) -> ChapterScript:
            _require_cue(script, cue_id)
            return _with_cues(script, [cue for cue in script.cues if cue.id != cue_id])

        return self._edit(project_id, chapter, remove, expected)

    def update_scene(
        self,
        project_id: str,
        chapter: int,
        scene_id: str,
        changes: Mapping[str, object],
        *,
        expected: Expected = None,
    ) -> Edited[Scene]:
        """Change where a scene takes place and what is heard throughout it.

        ``changes`` holds only the fields to change, by the names they have in ``Scene``.
        """

        def change(_: Chapter, script: ChapterScript) -> ChapterScript:
            before = require_scene(script, scene_id)
            wanted = Scene.model_validate({**before.model_dump(), **changes})
            for background in wanted.ambience:
                _named(background.sound)
            scene = decided_scene(before, wanted)
            scenes = tuple(scene if s.id == scene_id else s for s in script.scenes)
            return script.model_copy(update={"scenes": scenes, "sounds_edited": True})

        script = self._edit(project_id, chapter, change, expected)
        return Edited(require_scene(script, scene_id), script)

    def _edit(
        self, project_id: str, chapter: int, change: Change, expected: Expected
    ) -> ChapterScript:
        return edit_script(self._ws.store.open(project_id), chapter, change, expected)


def _with_cues(script: ChapterScript, cues: Iterable[SoundCue]) -> ChapterScript:
    ordered = tuple(sorted(cues, key=lambda cue: cue.at))
    return script.model_copy(update={"cues": ordered, "sounds_edited": True})


def _named(sound: str) -> str:
    if not sound.strip():
        raise InvalidChangeError("Say in a few words what is to be heard.")
    return sound.strip()


def _require_cue(script: ChapterScript, cue_id: str) -> SoundCue:
    found = next((cue for cue in script.cues if cue.id == cue_id), None)
    if found is None:
        raise NotFoundError(f"There is no sound “{cue_id}” in chapter {script.chapter + 1}.")
    return found


def require_scene(script: ChapterScript, scene_id: str) -> Scene:
    """Return a scene or say that there is none."""
    found = next((scene for scene in script.scenes if scene.id == scene_id), None)
    if found is None:
        raise NotFoundError(f"There is no scene “{scene_id}” in chapter {script.chapter + 1}.")
    return found
