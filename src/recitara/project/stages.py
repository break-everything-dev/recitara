"""Works out what is done, what is out of date and what is missing.

Everything here is derived: a chapter's audio is current if it was made from exactly the
text, script, voices and settings that are on disk now. Nobody has to remember to mark
anything as changed, and editing the files by hand works too.
"""

import hashlib
import json
from collections.abc import Collection, Iterable
from typing import TYPE_CHECKING, Any

from pydantic import JsonValue

from recitara.casting import needs_voice
from recitara.contract.editing.lines import needs_check
from recitara.contract.projects import Stages, StageState
from recitara.domain.book import Chapter
from recitara.domain.cast import NARRATOR_ID, Cast, Character
from recitara.domain.pronunciation import WordList
from recitara.domain.script import ChapterScript
from recitara.domain.settings import CastMode, OutputSettings, ProductionSettings
from recitara.domain.voice import EngineVoice
from recitara.project.lexicon import audible_in
from recitara.project.manifest import Manifest, RenderRecord
from recitara.project.wording import chapters_text
from recitara.render import SOUND_VERSION

if TYPE_CHECKING:
    from recitara.project.folder import Project


def included(project: "Project", manifest: Manifest) -> list[Chapter]:
    """Return the chapters that belong in the audiobook."""
    return [c for c in project.book().chapters if c.index not in manifest.excluded]


def lines_to_check(script: ChapterScript) -> int:
    """Count the lines whose speaker is little more than a guess and was not confirmed."""
    return sum(map(needs_check, script.segments))


def current_stages(project: "Project", manifest: Manifest) -> Stages:
    """Return the state of every step."""
    chapters = included(project, manifest)
    cast = project.cast()
    analysed = _analysed(project, chapters, cast)
    if cast is None:
        return Stages(ingested=StageState(done=True), analysed=analysed)
    return Stages(
        ingested=StageState(done=True),
        analysed=analysed,
        cast=_cast(cast, manifest),
        rendered=_rendered(project, manifest, chapters, cast),
        exported=_exported(project, manifest),
    )


def _analysed(project: "Project", chapters: list[Chapter], cast: Cast | None) -> StageState:
    pending = tuple(c.index for c in chapters if project.script(c.index) is None)
    started = cast is not None and len(pending) < len(chapters)
    if not started:
        return StageState(pending=pending, message="The book has not been analysed yet.")
    return StageState(
        done=not pending,
        stale=bool(pending),
        pending=pending,
        message=_count(pending, "has not been analysed yet.", "have not been analysed yet."),
    )


def _cast(cast: Cast, manifest: Manifest) -> StageState:
    voiceless = [c.name for c in cast.characters if not has_voices(cast, c, manifest.engine)]
    if not manifest.engine or len(voiceless) == len(cast.characters):
        return StageState(message="Nobody has a voice yet.")
    if voiceless:
        return StageState(done=False, stale=True, message=f"Without a voice: {_names(voiceless)}.")
    return StageState(done=True)


def has_voices(cast: Cast, character: Character, engine: str) -> bool:
    """Tell whether a character can speak on ``engine`` throughout the book.

    Somebody who borrows a voice, like the narrator of a first-person book, always can.
    """
    everything = (character.voices, *(phase.voices for phase in character.phases))
    return not needs_voice(cast, character) or all(engine in voices for voices in everything)


def _rendered(
    project: "Project", manifest: Manifest, chapters: list[Chapter], cast: Cast
) -> StageState:
    records = {c.index: project.render_record(c.index) for c in chapters}
    missing = [index for index, record in records.items() if record is None]
    if len(missing) == len(chapters):
        return StageState(pending=tuple(missing), message="Nothing has been recorded yet.")
    stale: list[int] = []
    remix: list[int] = []
    for chapter in chapters:
        record = records[chapter.index]
        if record is None or is_current(project, manifest, chapter, cast, record):
            continue
        only_mixing = has_current_speech(project, manifest, chapter, cast, record)
        (remix if only_mixing else stale).append(chapter.index)
    sentences = (
        _count(stale, "needs re-recording.", "need re-recording."),
        _count(
            remix,
            "will be put together again (seconds).",
            "will be put together again (seconds each).",
        ),
        _count(missing, "has not been recorded yet.", "have not been recorded yet."),
    )
    return StageState(
        done=not missing,
        stale=bool(stale or remix),
        pending=tuple(sorted((*stale, *remix, *missing))),
        remix_only=tuple(remix),
        message=" ".join(s for s in sentences if s),
    )


def is_current(
    project: "Project", manifest: Manifest, chapter: Chapter, cast: Cast, record: RenderRecord
) -> bool:
    """Tell whether recording ``chapter`` again would give the same result."""
    script = project.script(chapter.index)
    return script is not None and record.fingerprint == render_fingerprint(
        chapter, script, cast, manifest, project.words()
    )


def has_current_speech(
    project: "Project", manifest: Manifest, chapter: Chapter, cast: Cast, record: RenderRecord
) -> bool:
    """Tell whether every line can stay, and only what is around the voices changed."""
    script = project.script(chapter.index)
    return script is not None and record.speech == speech_fingerprint(
        chapter, script, cast, manifest, project.words()
    )


def _exported(project: "Project", manifest: Manifest) -> StageState:
    export = manifest.export
    if export is None:
        return StageState(message="Nothing has been exported yet.")
    wanted = {chapter.index for chapter in included(project, manifest)}
    others = (
        wanted != set(export.chapters) if export.whole else not wanted.issuperset(export.chapters)
    )
    stale = others or export.fingerprint != export_fingerprint(project, manifest, export.chapters)
    # Some chapters were asked for by name, so that is done. The others have no files yet.
    without = () if export.whole else tuple(sorted(wanted.difference(export.chapters)))
    message = "Something changed since the last export." if stale else ""
    if without and not stale:
        message = f"The finished files do not have {chapters_text(len(without))} yet."
    return StageState(done=True, stale=stale, pending=without, message=message)


# --- Fingerprints --------------------------------------------------------------------

# How we know something cannot be heard. Leaving it out means that confirming what the
# analysis guessed does not cost a new recording.
_WHY = {"basis": True, "reason": True, "evidence": True}
_PROVENANCE: dict[str, Any] = {
    "sounds_edited": True,
    "segments": {"__all__": {"speaker_basis": True, "speaker_confidence": True, "delivery": _WHY}},
    "scenes": {"__all__": {"ambience": {"__all__": _WHY}}},
    "cues": {"__all__": _WHY},
}


def render_fingerprint(
    chapter: Chapter,
    script: ChapterScript,
    cast: Cast,
    manifest: Manifest,
    words: WordList | None = None,
) -> str:
    """Digest everything that shapes how one chapter sounds, and nothing else.

    Only the characters who speak in the chapter count, and of those only what can be
    heard. So a new voice for one of them, or a corrected summary, does not send the
    whole book back to the studio.
    """
    settings = manifest.settings
    single = settings.cast_mode is CastMode.SINGLE_READER
    speakers = {NARRATOR_ID} if single else {NARRATOR_ID, *(s.speaker for s in script.segments)}
    if cast.narrator_is:
        speakers.add(cast.narrator_is)
    return _digest(
        {
            "chapter": chapter.model_dump(mode="json", exclude={"title"}),
            "script": script.model_dump(mode="json", exclude=_PROVENANCE),
            "narrator_is": cast.narrator_is,
            "cast": [_audible(c, manifest.engine) for c in cast.characters if c.id in speakers],
            "settings": _audible_settings(settings),
            "engine": manifest.engine,
            **audible_in(chapter, manifest, cast, words),
            "sound": SOUND_VERSION,
        }
    )


def _audible(character: Character, engine: str) -> JsonValue:
    def sound(voices: dict[str, EngineVoice]) -> JsonValue:
        voice = voices.get(engine)
        return voice.model_dump(mode="json", exclude={"label"}) if voice else None

    return {
        "id": character.id,
        "voice": sound(character.voices),
        "phases": [
            [phase.chapter, phase.paragraph, phase.glide, sound(phase.voices)]
            for phase in character.phases
        ],
    }


def _audible_settings(settings: ProductionSettings) -> JsonValue:
    data = settings.model_dump(mode="json", exclude={"engine", "output"})
    mastering = {"sample_rate", "loudness_lufs", "peak_dbtp"}
    data["output"] = settings.output.model_dump(mode="json", include=mastering)
    return data


def speech_fingerprint(
    chapter: Chapter,
    script: ChapterScript,
    cast: Cast,
    manifest: Manifest,
    words: WordList | None = None,
) -> str:
    """Digest only what shapes the voices: no sounds, no pauses, no mastering."""
    usual = ProductionSettings()
    around = {"soundscape": usual.soundscape, "pauses": usual.pauses, "output": usual.output}
    settings = manifest.settings.model_copy(update=around)
    return render_fingerprint(
        chapter,
        script.model_copy(update={"scenes": (), "cues": ()}),
        cast,
        manifest.model_copy(update={"settings": settings}),
        words,
    )


def export_fingerprint(
    project: "Project",
    manifest: Manifest,
    chapters: Iterable[int],
    output: OutputSettings | None = None,
) -> str:
    """Digest everything that ends up in the exported files."""
    book = project.book()
    titles = {c.index: c.title for c in book.chapters}
    records = {index: project.render_record(index) for index in chapters}
    cover = project.cover
    outputs = (output or manifest.settings.output).model_dump(mode="json")
    if outputs["name_source"]:
        del outputs["name_source"]  # As it was before there was a choice: those files are current.
    return _digest(
        {
            "metadata": book.metadata.model_dump(mode="json"),
            "output": outputs,
            "cover": hashlib.sha256(cover.read_bytes()).hexdigest() if cover else "",
            "chapters": [
                [index, titles.get(index), record.finished_at.isoformat() if record else None]
                for index, record in records.items()
            ],
        }
    )


def _digest(value: JsonValue) -> str:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


# --- Wording -------------------------------------------------------------------------


def _count(chapters: Collection[int], one: str, many: str) -> str:
    if not chapters:
        return ""
    return f"1 chapter {one}" if len(chapters) == 1 else f"{len(chapters)} chapters {many}"


def _names(names: list[str]) -> str:
    shown = ", ".join(names[:3])
    return f"{shown} and {len(names) - 3} more" if len(names) > 3 else shown
