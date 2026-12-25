"""Having the book read by a language model, or by rules."""

from collections.abc import Sequence

from recitara.analysis import with_line_counts
from recitara.contract.outcomes import AnalyseOutcome
from recitara.contract.projects import AnalysisRecord
from recitara.domain.cast import Cast
from recitara.domain.script import ChapterScript
from recitara.ports import EngineUnavailableError, LanguageModel, NullProgress, Progress
from recitara.project.by_hand import RELAY, Asker, Mailbox
from recitara.project.casts import Casts
from recitara.project.decisions import keep_decisions
from recitara.project.folder import Project
from recitara.project.manifest import now
from recitara.project.scripts import checked
from recitara.project.stages import included
from recitara.project.wording import chapters_text, voices_text
from recitara.project.words import Words
from recitara.project.workspace import Workspace


class Reading:
    """The analysis use case."""

    def __init__(self, workspace: Workspace, casts: Casts, words: Words) -> None:
        self._ws = workspace
        self._casts = casts
        self._words = words

    def model_name(self, provider: str = "", model: str = "") -> str:
        """Return the full name of the model that would read, or ``""`` for the rules."""
        reader = self._ws.language_model(provider, model)
        return reader.name if reader else ""

    def is_by_hand(self, provider: str = "") -> bool:
        """Tell whether a person carries the questions to a chat and back."""
        return (provider or self._ws.config.load().llm_provider) == RELAY

    def analyse(
        self,
        project_id: str,
        *,
        provider: str = "",
        model: str = "",
        chapters: Sequence[int] | None = None,
        progress: Progress | None = None,
    ) -> AnalyseOutcome:
        """Work out who speaks and how, then give everyone a voice.

        ``provider`` and ``model`` override the user's defaults; provider ``none`` reads by
        rules. What the user decided earlier survives, also when it was decided while the
        analysis was running.
        """
        project = self._ws.store.open(project_id)
        if isinstance(progress, Asker) and self.is_by_hand(provider):
            progress.asks_through(Mailbox(self._ws.model_address(RELAY)))
        reader = self._ws.language_model(provider, model)
        self._fetch_readers(project, progress)
        with project.working():
            manifest = project.manifest()
            wanted = [project.chapter(n).index for n in chapters or ()] or [
                c.index for c in included(project, manifest)
            ]
            before = project.cast()
            found = self._ws.tools.analyse_book(
                project.book(),
                reader,
                existing_cast=before,
                chapters=wanted,
                cache_dir=project.cache_dir / "analysis",
                progress=progress,
            )
            cast = self._save(project, before, found.cast, found.scripts, reader)
            warnings = [] if reader else [_BY_RULES]
            warnings += found.warnings
            warnings += self._words.look_for(project, reader, progress)
            warnings += self._voice_everyone(project_id)
        return AnalyseOutcome(
            summary=f"Found {voices_text(len(cast.characters))} in {chapters_text(len(wanted))}.",
            warnings=tuple(warnings),
            characters=len(cast.characters),
            chapters=tuple(wanted),
            model=reader.name if reader else "",
        )

    def _save(
        self,
        project: Project,
        before: Cast | None,
        found: Cast,
        scripts: Sequence[ChapterScript],
        reader: LanguageModel | None,
    ) -> Cast:
        cast = found.model_copy(
            update={"characters": tuple(self._ws.tools.design_voice(c) for c in found.characters)}
        )
        with project.changing() as changes:
            stored = project.cast()
            cast = _with_edits_since(before, stored, _with_own_stages(stored, cast))
            ready = {}
            for script in scripts:
                old = project.script(script.chapter)
                ready[script.chapter] = keep_decisions(old, script) if old else script
            cast = _with_everyone_who_speaks(project, ready, stored, cast)
            # Lines in chapters that are left out do not count: they need no voice.
            heard = [c.index for c in included(project, changes.manifest)]
            scripts_now = [ready.get(index) or project.script(index) for index in heard]
            cast = with_line_counts(cast, [script for script in scripts_now if script])
            known = {character.id for character in cast.characters}
            for index, script in ready.items():
                checked(project.chapter(index), script, known)
            for script in ready.values():
                project.save_script(script)
            project.save_cast(cast)
            name = reader.name if reader else ""
            changes.set(analysis=AnalysisRecord(model=name, finished_at=now()))
        return cast

    def _fetch_readers(self, project: Project, progress: Progress | None) -> None:
        try:
            self._ws.fetch_readers(project, progress or NullProgress())
        except EngineUnavailableError:
            return  # Then nobody gets a voice, and the outcome says why.

    def _voice_everyone(self, project_id: str) -> list[str]:
        try:
            self._casts.voice_everyone(project_id)
        except EngineUnavailableError as error:
            # The reading may have taken an hour; do not throw it away over this.
            return [f"Nobody has a voice yet. {error}"]
        return []


_BY_RULES = (
    "No language model was used, so only lines with a clear “said …” have a speaker of their "
    "own. Choose a model in the settings for a real cast."
)


def _with_own_stages(stored: Cast | None, found: Cast) -> Cast:
    """Keep the stages of life of everybody for whom the user changed them."""
    for character in stored.characters if stored else ():
        fresh = found.get(character.id)
        if character.phases_edited and fresh is not None:
            own = {"phases": character.phases, "phases_edited": True}
            found = found.replace(fresh.model_copy(update=own))
    return found


def _with_edits_since(before: Cast | None, now_stored: Cast | None, found: Cast) -> Cast:
    """Prefer characters that were edited while the analysis was running."""
    if now_stored is None or now_stored == before:
        return found
    for character in now_stored.characters:
        if before is None or before.get(character.id) != character:
            fresh = found.get(character.id)
            lines = fresh.line_count if fresh else character.line_count
            found = found.replace(character.model_copy(update={"line_count": lines}))
    return found


def _with_everyone_who_speaks(
    project: Project, new: dict[int, ChapterScript], stored: Cast | None, cast: Cast
) -> Cast:
    """Keep earlier characters that a new analysis missed but that still have lines."""
    scripts = [new.get(c.index) or project.script(c.index) for c in project.book().chapters]
    for speaker in sorted({s.speaker for script in scripts if script for s in script.segments}):
        if cast.get(speaker) is None and stored and (character := stored.get(speaker)):
            cast = cast.replace(character)
    return cast
