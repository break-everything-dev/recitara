"""Recording chapters."""

import shutil
from collections.abc import Sequence
from pathlib import Path

from recitara.contract.errors import InvalidChangeError
from recitara.contract.outcomes import RenderOutcome
from recitara.contract.projects import CheckCounts
from recitara.domain.book import Chapter
from recitara.domain.script import verify_coverage
from recitara.ports import NullProgress, Progress, RecitaraError, SpeechEngine
from recitara.project.casts import Casts, require_cast
from recitara.project.checks import keep_acceptance
from recitara.project.folder import Project
from recitara.project.lexicon import lexicon_for
from recitara.project.manifest import RenderRecord, now
from recitara.project.progress import ChapterProgress
from recitara.project.scripts import require_script
from recitara.project.stages import (
    has_current_speech,
    included,
    is_current,
    render_fingerprint,
    speech_fingerprint,
)
from recitara.project.wording import chapters_text, duration_text
from recitara.project.words import Words
from recitara.project.workspace import Workspace

_CHECK_LATER = (
    "The lines were not compared with the text, because the listening model is not on this "
    "computer. Start the recording again once you can go online. That fetches the model and only "
    "listens: nothing that is fine is spoken anew."
)


class Production:
    """The recording use cases."""

    def __init__(self, workspace: Workspace, casts: Casts, words: Words) -> None:
        self._ws = workspace
        self._casts = casts
        self._words = words

    def check_ready(self, project_id: str) -> None:
        """Raise if the project's engine cannot be used. Better now than after the analysis."""
        with self._ws.engine_for(self._ws.store.open(project_id), speaks=False):
            return

    def render(
        self,
        project_id: str,
        *,
        chapters: Sequence[int] | None = None,
        force: bool = False,
        progress: Progress | None = None,
    ) -> RenderOutcome:
        """Record every chapter that is missing or out of date.

        ``force`` records the given chapters from scratch, throwing cached speech away.
        Finished chapters are kept whatever happens to the ones after them.
        """
        project = self._ws.store.open(project_id)
        with (
            project.working(),
            self._ws.engine_for(project, progress=progress or NullProgress()) as engine,
        ):
            wanted = self._wanted(project, chapters)
            for chapter in wanted:
                require_script(project, chapter.index)
            self._ws.fetch_readers(project, progress or NullProgress())
            self._casts.complete(project, engine)
            self._words.ask_the_voice(project, engine)
            if force or not all(self._is_done(project, c) for c in wanted):
                self._ws.fetch_ears(project.manifest().settings, progress or NullProgress())
            # Without a connection, there is still nobody to catch up on the checks.
            todo = [c for c in wanted if force or not self._is_done(project, c, for_now=True)]
            checked = [c.index for c in todo if not force and self._up_to_date(project, c)]
            remix = [c.index for c in todo if not force and self._speech_is_current(project, c)]
            steps = ChapterProgress(progress or NullProgress(), todo, "render")
            for chapter in todo:
                if force:
                    shutil.rmtree(speech_cache(project, chapter.index), ignore_errors=True)
                self._record(project, chapter.index, engine, steps.start(chapter))
            steps.finish()
        return _outcome(project, wanted, todo, remix, checked)

    def todo(
        self, project_id: str, chapters: Sequence[int] | None = None, *, force: bool = False
    ) -> list[int]:
        """Return the chapters that ``render`` would work on, by their index."""
        project = self._ws.store.open(project_id)
        everything = force or project.cast() is None
        return [
            c.index
            for c in self._wanted(project, chapters)
            if everything or not self._is_done(project, c)
        ]

    def as_recorded(
        self, project_id: str, chapters: Sequence[int] | None = None
    ) -> RenderOutcome | None:
        """Return what is there if nothing has to be recorded, or else ``None``."""
        project = self._ws.store.open(project_id)
        wanted = self._wanted(project, chapters)
        if project.cast() is None or not all(self._is_done(project, c) for c in wanted):
            return None
        return _outcome(project, wanted, [], [])

    def _wanted(self, project: Project, chapters: Sequence[int] | None) -> list[Chapter]:
        manifest = project.manifest()
        if chapters is None:
            return included(project, manifest)
        left_out = [n for n in chapters if n in manifest.excluded]
        if left_out:
            raise InvalidChangeError(f"Chapter {left_out[0] + 1} is left out of this audiobook.")
        return [project.chapter(n) for n in sorted(set(chapters))]

    def _is_done(self, project: Project, chapter: Chapter, *, for_now: bool = False) -> bool:
        """Whether a chapter needs nothing; ``for_now``: nothing that could be done right away."""
        return self._up_to_date(project, chapter) and not self._ws.can_catch_up(
            project.manifest().settings, project.report(chapter.index), at_once=for_now
        )

    def _up_to_date(self, project: Project, chapter: Chapter) -> bool:
        record = project.render_record(chapter.index)
        return record is not None and is_current(
            project, project.manifest(), chapter, require_cast(project), record
        )

    def _speech_is_current(self, project: Project, chapter: Chapter) -> bool:
        record = project.render_record(chapter.index)
        return record is not None and has_current_speech(
            project, project.manifest(), chapter, require_cast(project), record
        )

    def _record(
        self, project: Project, index: int, engine: SpeechEngine, progress: Progress
    ) -> None:
        # Everything is read anew for each chapter: people edit while they wait.
        manifest = project.manifest()
        if manifest.engine != engine.info.id:
            raise RecitaraError(
                "The speech engine was changed while recording. Start again to go on with the "
                "new one."
            )
        chapter, script = project.chapter(index), require_script(project, index)
        cast = self._casts.complete(project, engine)
        words = project.words()
        verify_coverage(chapter, script)
        settings = manifest.settings
        target = project.audio_path(index)
        draft = target.with_name(f".new-{target.name}")
        draft.parent.mkdir(exist_ok=True)
        recogniser, waits = self._ws.ears(settings)
        try:
            result = self._ws.tools.render_chapter(
                chapter,
                script,
                cast,
                settings,
                engine=engine,
                sounds=self._ws.sounds() if settings.soundscape.enabled else None,
                recogniser=recogniser,
                target=draft,
                cache_dir=speech_cache(project, index),
                lexicon=lexicon_for(manifest, cast, words),
                progress=progress,
            )
            record = RenderRecord(
                fingerprint=render_fingerprint(chapter, script, cast, manifest, words),
                speech=speech_fingerprint(chapter, script, cast, manifest, words),
                engine=engine.info.id,
                duration_s=result.duration_s,
                finished_at=now(),
                timeline=result.timeline,
                credits=result.credits,
            )
            with project.changing():
                result.path.replace(target)
                report = keep_acceptance(project.report(index), result.report)
                report = report.model_copy(update={"waits_for_check": waits})
                project.save_render(record, report)
        finally:
            draft.unlink(missing_ok=True)


def speech_cache(project: Project, chapter: int) -> Path:
    """One folder per chapter, so that a chapter can be recorded from scratch on its own."""
    return project.cache_dir / "speech" / f"ch-{chapter + 1:03}"


def _outcome(
    project: Project,
    wanted: Sequence[Chapter],
    todo: Sequence[Chapter],
    remixed: Sequence[int],
    checked: Sequence[int] = (),
) -> RenderOutcome:
    done = [c.index for c in todo]
    recorded = [index for index in done if index not in remixed]
    remixed = [index for index in remixed if index not in checked]
    records = [record for c in wanted if (record := project.render_record(c.index))]
    reports = [report for c in wanted if (report := project.report(c.index))]
    counts = [CheckCounts.of(report) for report in reports]
    checks = CheckCounts(
        **{name: sum(getattr(c, name) for c in counts) for name in CheckCounts.model_fields}
    )
    duration = sum(r.duration_s for r in records)
    warnings = []
    if doubtful := checks.failed:
        warnings.append(
            "1 line may not say exactly what is written. Listen to it."
            if doubtful == 1
            else f"{doubtful} lines may not say exactly what is written. Listen to them."
        )
    asked = project.manifest().settings.validation
    listens = asked.enabled and asked.recogniser != "none"
    if listens and any(r.waits_for_check for r in reports):
        warnings.append(_CHECK_LATER)
    elif listens and any(not r.recogniser for r in reports):
        warnings.append(
            "No speech recogniser is installed, so the words were not compared with the text."
        )
    what = [
        f"recorded {chapters_text(len(recorded))}" if recorded else "",
        f"put {chapters_text(len(remixed))} together again" if remixed else "",
        f"checked {chapters_text(len(checked))}" if checked else "",
    ]
    summary = " and ".join(part for part in what if part) or "everything was up to date"
    return RenderOutcome(
        summary=f"{summary[0].upper()}{summary[1:]}; {duration_text(duration)} in all.",
        warnings=tuple(warnings),
        recorded=tuple(recorded),
        remixed=tuple(remixed),
        checked=tuple(checked),
        unchanged=tuple(c.index for c in wanted if c.index not in done),
        duration_s=duration,
        checks=checks,
    )
