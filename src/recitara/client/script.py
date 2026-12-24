"""Who says what, chapter by chapter. All versions here are those of the chapter's script."""

from recitara.client.calls import Calls, Versioned, at, version_in
from recitara.contract.requests import CuePatch, CueRequest, ScenePatch, SegmentPatch
from recitara.domain.script import ChapterScript, Scene, Segment, SoundCue


class ScriptCalls(Calls):
    """``/api/projects/{id}/script/{n}``."""

    def script(self, project: str, chapter: int) -> Versioned[ChapterScript]:
        """Return the script of a chapter."""
        return self._get_versioned(ChapterScript, _script(project, chapter))

    def replace_script(
        self, project: str, script: ChapterScript, *, based_on: str | None = None
    ) -> Versioned[ChapterScript]:
        """Store an edited script. Refused unless every word is still spoken exactly once."""
        path = _script(project, script.chapter)
        return self._change("PUT", ChapterScript, path, script, based_on)

    def update_segment(
        self,
        project: str,
        chapter: int,
        segment: str,
        patch: SegmentPatch,
        *,
        based_on: str | None = None,
    ) -> Versioned[Segment]:
        """Give a line to somebody else, or direct it differently."""
        path = _script(project, chapter, "segments", segment)
        return self._change("PATCH", Segment, path, patch, based_on)

    def retake(self, project: str, chapter: int, segment: str) -> Versioned[Segment]:
        """Have a line recorded afresh next time."""
        path = _script(project, chapter, "segments", segment, "retake")
        return self._change("POST", Segment, path, None, None)

    def preview(self, project: str, chapter: int, segment: str) -> bytes:
        """Hear a line as it will sound in the chapter, without ambience: a WAV file."""
        path = _script(project, chapter, "segments", segment, "preview")
        return self._ask("POST", path).content

    def add_cue(
        self, project: str, chapter: int, request: CueRequest, *, based_on: str | None = None
    ) -> Versioned[SoundCue]:
        """Have a sound at a place in the text."""
        path = _script(project, chapter, "cues")
        return self._change("POST", SoundCue, path, request, based_on)

    def update_cue(
        self,
        project: str,
        chapter: int,
        cue: str,
        patch: CuePatch,
        *,
        based_on: str | None = None,
    ) -> Versioned[SoundCue]:
        """Change a sound or its level."""
        path = _script(project, chapter, "cues", cue)
        return self._change("PATCH", SoundCue, path, patch, based_on)

    def remove_cue(
        self, project: str, chapter: int, cue: str, *, based_on: str | None = None
    ) -> str:
        """Take a sound out for good. Return the new version of the script."""
        path = _script(project, chapter, "cues", cue)
        return version_in(self._ask("DELETE", path, based_on=based_on))

    def update_scene(
        self,
        project: str,
        chapter: int,
        scene: str,
        patch: ScenePatch,
        *,
        based_on: str | None = None,
    ) -> Versioned[Scene]:
        """Change where a scene takes place and what is heard throughout it."""
        path = _script(project, chapter, "scenes", scene)
        return self._change("PATCH", Scene, path, patch, based_on)


def _script(project: str, chapter: int, *parts: str) -> str:
    return at("projects", project, "script", chapter, *parts)
