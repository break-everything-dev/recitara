"""Going the whole way from a book to audio files as one job."""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypeVar

from recitara.contract.downloads import Announcement
from recitara.contract.errors import NotReadyError
from recitara.contract.jobs import JobKind
from recitara.contract.outcomes import AnalyseOutcome, MakeOutcome
from recitara.ports import Progress
from recitara.project import ffmpeg
from recitara.project.downloads import Downloads
from recitara.project.production import Production
from recitara.project.progress import Stepper
from recitara.project.publishing import Publishing
from recitara.project.reading import Reading
from recitara.project.stages import current_stages
from recitara.project.workspace import Workspace

T = TypeVar("T")


class Making:
    """The use case behind one button: read, record, write the files."""

    def __init__(
        self,
        workspace: Workspace,
        reading: Reading,
        production: Production,
        publishing: Publishing,
        downloads: Downloads,
    ) -> None:
        self._ws = workspace
        self._downloads = downloads
        self._reading = reading
        self._production = production
        self._publishing = publishing

    def check_ready(self, project_id: str) -> None:
        """Raise if the last step could not succeed. Better now than after hours of work."""
        if advice := ffmpeg.missing():
            raise NotReadyError(advice)
        self._production.check_ready(project_id)

    def begins_with(
        self,
        project_id: str,
        *,
        provider: str = "",
        model: str = "",
        chapters: Sequence[int] | None = None,
        force: bool = False,
    ) -> JobKind:
        """Return the first step that is not done yet. Writing the files always is one."""
        if self._has_to_read(project_id, provider, model, chapters):
            return JobKind.ANALYSE
        if force or self._production.as_recorded(project_id, chapters) is None:
            return JobKind.RENDER
        return JobKind.EXPORT

    def will_fetch(
        self,
        project_id: str,
        kind: JobKind,
        *,
        provider: str = "",
        model: str = "",
        chapters: Sequence[int] | None = None,
        force: bool = False,
    ) -> Announcement:
        """Say what reading, recording or both would fetch from the internet."""
        first = kind
        if kind is JobKind.MAKE:
            first = self.begins_with(
                project_id, provider=provider, model=model, chapters=chapters, force=force
            )
        if first is JobKind.EXPORT:
            return Announcement()
        return self._downloads.for_work(
            project_id,
            reads=first is JobKind.ANALYSE,
            records=kind is not JobKind.ANALYSE,
            chapters=chapters,
            force=force,
        )

    def make(
        self,
        project_id: str,
        *,
        provider: str = "",
        model: str = "",
        chapters: Sequence[int] | None = None,
        folder: Path | None = None,
        force: bool = False,
        progress: Progress | None = None,
    ) -> MakeOutcome:
        """Do whatever is missing or no longer fits, up to the finished files.

        Naming another ``provider`` or ``model`` than last time has the book read again.
        ``force`` records from scratch what is up to date as well.
        """
        self.check_ready(project_id)
        reads = self._has_to_read(project_id, provider, model, chapters)
        anew = reads or force
        rendered = None if anew else self._production.as_recorded(project_id, chapters)
        steps = [JobKind.ANALYSE] if reads else []
        steps += [JobKind.EXPORT] if rendered else [JobKind.RENDER, JobKind.EXPORT]
        if not rendered:
            # First of all: a reading may take an hour, and must not end at a missing connection.
            self._downloads.fetch_for_recording(project_id, progress)

        def step(kind: JobKind, work: Callable[[], T]) -> T:
            if isinstance(progress, Stepper):
                progress.begins(kind, steps.index(kind) + 1, len(steps))
            return work()

        analysed: AnalyseOutcome | None = None
        if reads:
            analysed = step(
                JobKind.ANALYSE,
                lambda: self._reading.analyse(
                    project_id,
                    provider=provider,
                    model=model,
                    chapters=chapters,
                    progress=progress,
                ),
            )
        rendered = rendered or step(
            JobKind.RENDER,
            lambda: self._production.render(
                project_id, chapters=chapters, force=force, progress=progress
            ),
        )
        exported = step(
            JobKind.EXPORT,
            lambda: self._publishing.export(
                project_id, chapters=chapters, out_dir=folder, progress=progress
            ),
        )
        warnings = [*(analysed.warnings if analysed else ()), *rendered.warnings]
        return MakeOutcome(
            summary=exported.summary,
            warnings=(*warnings, *exported.warnings),
            analysed=analysed,
            rendered=rendered,
            exported=exported,
        )

    def _has_to_read(
        self, project_id: str, provider: str, model: str, chapters: Sequence[int] | None
    ) -> bool:
        project = self._ws.store.open(project_id)
        manifest = project.manifest()
        missing = set(current_stages(project, manifest).analysed.pending)
        if chapters is not None:
            missing &= set(chapters)
        if missing or not (provider or model):
            return bool(missing)
        used = manifest.analysis.model if manifest.analysis else ""
        return self._reading.model_name(provider, model) != used
