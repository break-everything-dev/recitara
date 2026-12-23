"""Editing the character dictionary and giving its entries voices."""

import tempfile
from collections.abc import Collection
from pathlib import Path

from recitara.casting import needs_voice
from recitara.contract.casts import MergeReport
from recitara.contract.errors import InvalidChangeError, NotFoundError, NotReadyError
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID, Cast, Character
from recitara.ports import EngineUnavailableError, SpeechEngine
from recitara.project.decisions import decided_character, without_outdated_voices
from recitara.project.folder import Project
from recitara.project.lexicon import for_the_next_book
from recitara.project.stages import has_voices
from recitara.project.versions import Expected, require_unchanged
from recitara.project.workspace import Workspace

_RECAST_TRIES = 5


class Casts:
    """Use cases around the cast."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def get(self, project_id: str) -> Cast:
        """Return the cast."""
        return require_cast(self._ws.store.open(project_id))

    # --- Editing ---------------------------------------------------------------------

    def replace(self, project_id: str, cast: Cast, *, expected: Expected = None) -> Cast:
        """Store a whole edited cast."""
        project = self._ws.store.open(project_id)
        ids = [character.id for character in cast.characters]
        if len(set(ids)) < len(ids):
            raise InvalidChangeError("Two characters have the same id.")
        if NARRATOR_ID not in ids:
            raise InvalidChangeError("The cast needs a narrator.")
        if cast.narrator_is is not None and cast.narrator_is not in ids:
            raise InvalidChangeError("The person telling the story has to be in the cast.")
        with project.changing():
            before = project.cast() or Cast()
            require_unchanged("The cast", expected, before)
            speaking = _speakers(project) - {UNKNOWN_ID} - set(ids)
            if speaking:
                raise InvalidChangeError(
                    f"“{min(speaking)}” still has lines. Merge the entry with somebody instead "
                    "of removing it."
                )
            decided = tuple(decided_character(before.get(c.id), c) for c in cast.characters)
            cast = cast.model_copy(update={"characters": decided})
            project.save_cast(cast)
        return cast

    def replace_character(
        self, project_id: str, character: Character, *, expected: Expected = None
    ) -> Character:
        """Store one edited character, and find a new voice if the description changed.

        ``expected`` may name a version of the character or of the whole cast.
        """
        project = self._ws.store.open(project_id)
        with project.changing() as changes:
            cast = require_cast(project)
            before = require_character(cast, character.id)
            require_unchanged(before.name, expected, before, cast)
            decided = without_outdated_voices(before, decided_character(before, character))
            cast = cast.replace(decided)
            project.save_cast(cast)
            engine = changes.manifest.engine
        if not needs_voice(cast, decided) or has_voices(cast, decided, engine):
            return decided
        try:
            return require_character(self.voice_everyone(project_id), character.id)
        except EngineUnavailableError:
            return decided  # Cast without a voice until there is an engine again.

    def merge(self, project_id: str, *, keep: str, absorb: str) -> Cast:
        """Join two entries that turned out to be the same person."""
        if absorb == NARRATOR_ID:
            raise InvalidChangeError("The narrator cannot be absorbed. Swap the two.")
        if keep == absorb:
            raise InvalidChangeError("Choose two different characters.")
        with self._ws.store.open(project_id).changing() as changes:
            project = changes.project
            cast = require_cast(project)
            joined = _joined(require_character(cast, keep), require_character(cast, absorb))
            # Scripts first: should we be interrupted, nobody is left with lines but no
            # entry, and merging again finishes the job.
            _hand_over_lines(project, absorb, keep)
            merged = cast.replace(joined)
            merged = merged.model_copy(
                update={
                    "characters": tuple(c for c in merged.characters if c.id != absorb),
                    "narrator_is": keep if cast.narrator_is == absorb else cast.narrator_is,
                }
            )
            project.save_cast(merged)
        return merged

    # --- Voices ----------------------------------------------------------------------

    def voice_everyone(self, project_id: str) -> Cast:
        """Give a voice to everyone who has none on the project's engine."""
        project = self._ws.store.open(project_id)
        with self._ws.engine_for(project, speaks=False) as engine:
            return self.complete(project, engine)

    def complete(self, project: Project, engine: SpeechEngine) -> Cast:
        """Do the same with an engine at hand. Voices that exist are kept."""
        cast = require_cast(project)
        if all(has_voices(cast, character, engine.info.id) for character in cast.characters):
            return cast
        seed = project.manifest().settings.seed
        # Designing voices can take minutes, so it happens without holding the lock.
        voiced = self._ws.tools.assign_voices(cast, engine, seed=seed)
        return self._adopt_voices(project, voiced, engine.info.id)

    def recast(self, project_id: str, character_id: str) -> Character:
        """Give a character another voice that fits the same description."""
        project = self._ws.store.open(project_id)
        with self._ws.engine_for(project, speaks=False) as engine:
            self.complete(project, engine)  # The others' voices are what to differ from.
            with project.changing() as changes:
                cast = require_cast(project)
                character = require_character(cast, character_id)
                if character.voice_locked:
                    raise InvalidChangeError(
                        f"The voice of {character.name} is locked. Unlock it to choose another."
                    )
                cast = cast.replace(self._ws.tools.design_voice(character))
                project.save_cast(cast)
                manifest = changes.manifest
            used = character.voices.get(engine.info.id)
            count = manifest.recasts.get(character_id, 0)
            for _ in range(_RECAST_TRIES):
                # The same seed would give the same voice, and with few voices to choose
                # from another seed may do so too.
                count += 1
                voiced = self._ws.tools.assign_voices(
                    cast,
                    engine,
                    seed=manifest.settings.seed + count,
                    only={character_id},
                    force=True,
                )
                found = require_character(voiced, character_id)
                if found.voices.get(engine.info.id) != used:
                    break
            with project.changing() as changes:
                changes.set(recasts={**changes.manifest.recasts, character_id: count})
            adopted = self._adopt_voices(project, voiced, engine.info.id, only={character_id})
        return require_character(adopted, character_id)

    def _adopt_voices(
        self, project: Project, voiced: Cast, engine: str, only: Collection[str] | None = None
    ) -> Cast:
        """Copy new voices into the cast as it is now, which may have changed meanwhile."""
        with project.changing():
            cast = require_cast(project)
            for source in voiced.characters:
                target = cast.get(source.id)
                if target is None or (only is not None and source.id not in only):
                    continue
                if only is None and has_voices(cast, target, engine):
                    continue
                cast = cast.replace(_with_voices(target, source, engine))
            project.save_cast(cast)
        return cast

    # --- From book to book -----------------------------------------------------------

    def export(self, project_id: str, target: Path | None = None) -> Path:
        """Write the cast to a file that another project can import."""
        project = self._ws.store.open(project_id)
        cast = require_cast(project)
        cast = cast.model_copy(
            update={"words": for_the_next_book(project.manifest(), cast, project.words())}
        )
        file = target or project.cache_dir / f"{project.id}.cast.zip"
        file.parent.mkdir(parents=True, exist_ok=True)
        return self._ws.tools.export_cast(cast, file)

    def import_file(self, project_id: str, source: Path) -> MergeReport:
        """Bring in the voices of another book. Works before the analysis, too."""
        project = self._ws.store.open(project_id)
        imported = self._ws.tools.import_cast(source, project.voices_dir)
        with project.changing():
            current = project.cast() or Cast()
            merged, report = self._ws.tools.merge_cast(current, imported)
            designed = tuple(
                # Whoever is new here comes without the stages they had in the other book, so
                # there is nothing to protect from the analysis of this one.
                self._ws.tools.design_voice(c)
                if current.get(c.id)
                else self._ws.tools.design_voice(c.model_copy(update={"phases_edited": False}))
                for c in merged.characters
            )
            project.save_cast(merged.model_copy(update={"characters": designed}))
        try:
            self.voice_everyone(project_id)
        except EngineUnavailableError:
            return report  # They get their voices once an engine is installed.
        return report

    def import_project(self, project_id: str, other_id: str) -> MergeReport:
        """Bring in the voices of another project."""
        with tempfile.TemporaryDirectory(prefix="recitara-") as folder:
            file = self.export(other_id, Path(folder) / f"{other_id}.cast.zip")
            return self.import_file(project_id, file)


def require_cast(project: Project) -> Cast:
    """Return the cast or say what has to happen first."""
    cast = project.cast()
    if cast is None:
        raise NotReadyError("There is no cast yet. Analyse the book first.")
    return cast


def require_character(cast: Cast, character_id: str) -> Character:
    """Return a character or say that there is none."""
    character = cast.get(character_id)
    if character is None:
        raise NotFoundError(f"There is no character “{character_id}” in the cast.")
    return character


def _speakers(project: Project) -> set[str]:
    scripts = (project.script(chapter.index) for chapter in project.book().chapters)
    return {segment.speaker for script in scripts if script for segment in script.segments}


def _hand_over_lines(project: Project, old: str, new: str) -> None:
    for chapter in project.book().chapters:
        script = project.script(chapter.index)
        if script is None or all(segment.speaker != old for segment in script.segments):
            continue
        segments = tuple(
            s.model_copy(update={"speaker": new}) if s.speaker == old else s
            for s in script.segments
        )
        project.save_script(script.model_copy(update={"segments": segments}))


def _joined(keep: Character, absorb: Character) -> Character:
    names = dict.fromkeys((*keep.aliases, absorb.name, *absorb.aliases))
    names.pop(keep.name, None)
    traits = dict.fromkeys(trait.model_dump_json() for trait in keep.traits)
    return keep.model_copy(
        update={
            "aliases": tuple(names),
            "summary": keep.summary or absorb.summary,
            "traits": (
                *keep.traits,
                *(t for t in absorb.traits if t.model_dump_json() not in traits),
            ),
            "line_count": keep.line_count + absorb.line_count,
        }
    )


def _with_voices(target: Character, source: Character, engine: str) -> Character:
    """Give ``target`` the voices ``source`` has on ``engine``, for each phase too."""
    phases = tuple(
        phase.model_copy(update={"voices": {**phase.voices, engine: twin.voices[engine]}})
        if engine in twin.voices
        else phase
        for phase, twin in zip(target.phases, source.phases, strict=False)
    )
    voices = dict(target.voices)
    if engine in source.voices:
        voices[engine] = source.voices[engine]
    return target.model_copy(
        update={"voices": voices, "phases": (*phases, *target.phases[len(phases) :])}
    )
