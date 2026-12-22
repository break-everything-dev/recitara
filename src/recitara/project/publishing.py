"""Writing the files the user takes away."""

from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

from pydantic import Field

from recitara.domain.book import Chapter
from recitara.domain.settings import AudioFormat, OutputSettings
from recitara.export import FinishedChapter
from recitara.ports import Progress
from recitara.project.bundle import zip_of
from recitara.project.errors import NotFoundError, NotReadyError
from recitara.project.folder import Project
from recitara.project.manifest import ExportedFile, ExportRecord, now
from recitara.project.naming import is_hidden, natural_order
from recitara.project.outcome import Outcome, chapters_text, duration_text
from recitara.project.stages import current_stages, export_fingerprint, included
from recitara.project.views import OutputFile
from recitara.project.workspace import Workspace
from recitara.render import SoundCredit

_FORMATS = {f".{audio_format.value}": audio_format for audio_format in AudioFormat}


class ExportOutcome(Outcome):
    """What was written."""

    files: tuple[Path, ...] = Field(default=(), exclude=True)
    duration_s: float = 0.0


class Publishing:
    """The export use cases."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def export(
        self,
        project_id: str,
        *,
        output: OutputSettings | None = None,
        chapters: Sequence[int] | None = None,
        out_dir: Path | None = None,
        progress: Progress | None = None,
    ) -> ExportOutcome:
        """Encode the recorded chapters.

        ``output`` becomes the project's setting. Without ``chapters`` the book has to be
        complete: an audiobook with a hole in it must be asked for by name.
        """
        project = self._ws.store.open(project_id)
        with project.working():
            if output is not None:
                with project.changing() as changes:
                    settings = changes.manifest.settings.model_copy(update={"output": output})
                    changes.set(settings=settings)
            manifest = project.manifest()
            chosen = _chosen(project, chapters)
            finished = _finished(project, chosen)
            target = out_dir or project.output_dir
            target.mkdir(parents=True, exist_ok=True)
            # Digested first: what changes while we encode makes the result out of date.
            indexes = tuple(c.index for c in chosen)
            fingerprint = export_fingerprint(project, manifest, indexes)
            files = self._ws.tools.export_book(
                project.book().metadata,
                finished,
                manifest.settings.output,
                target,
                cover=project.cover,
                credits=_credits(project, indexes, self._engine_name(manifest.engine)),
                progress=progress,
            )
            record = ExportRecord(
                fingerprint=fingerprint,
                chapters=indexes,
                files=_labelled(files, indexes),
                finished_at=now(),
            )
            if out_dir is None and manifest.export:
                _remove_replaced(target, manifest.export, record)
            with project.changing() as changes:
                changes.set(export=record)
        stale = [n for n in current_stages(project, manifest).rendered.pending if n in indexes]
        duration = sum(chapter.duration_s for chapter in finished)
        audio = sum(file.suffix.lower() in _FORMATS for file in files)
        return ExportOutcome(
            summary=f"Wrote {'1 audio file' if audio == 1 else f'{audio} audio files'} with "
            f"{chapters_text(len(finished))}, {duration_text(duration)}.",
            warnings=(
                (f"{chapters_text(len(stale))} changed since the recording was made.",)
                if stale
                else ()
            ),
            files=tuple(files),
            duration_s=duration,
        )

    def files(self, project_id: str) -> list[OutputFile]:
        """List what is ready to be taken away."""
        project = self._ws.store.open(project_id)
        export = project.manifest().export
        chapters = {file.name: file.chapter for file in export.files} if export else {}
        if not project.output_dir.is_dir():
            return []
        return [
            OutputFile(
                name=path.name,
                size=path.stat().st_size,
                format=_FORMATS[path.suffix.lower()],
                chapter=chapters.get(path.name),
            )
            for path in sorted(project.output_dir.iterdir(), key=_by_name)
            if path.is_file() and path.suffix.lower() in _FORMATS and not path.name.startswith(".")
        ]

    def file(self, project_id: str, name: str) -> Path:
        """Return the path of one listed file. Any other name is refused."""
        if name not in {file.name for file in self.files(project_id)}:
            raise NotFoundError(f"There is no file “{name}”.")
        return self._ws.store.open(project_id).output_dir / name

    def bundle(self, project_id: str) -> Iterator[bytes]:
        """Yield a zip with everything in the output folder."""
        folder = self._ws.store.open(project_id).output_dir
        if not self.files(project_id):
            raise NotReadyError("There are no finished files yet. Export the book first.")
        files = [p for p in folder.iterdir() if p.is_file() and not is_hidden(Path(p.name))]
        return zip_of(sorted(files, key=_by_name))

    def _engine_name(self, engine_id: str) -> str:
        infos = self._ws.tools.list_engines()
        return next((info.name for info in infos if info.id == engine_id), engine_id)


def _by_name(path: Path) -> list[tuple[int, int | str]]:
    return natural_order(Path(path.name))


def _chosen(project: Project, chapters: Sequence[int] | None) -> list[Chapter]:
    if chapters is not None:
        return [project.chapter(index) for index in sorted(set(chapters))]
    return included(project, project.manifest())


def _finished(project: Project, chapters: Sequence[Chapter]) -> list[FinishedChapter]:
    records = [(chapter, project.render_record(chapter.index)) for chapter in chapters]
    missing = [chapter for chapter, record in records if record is None]
    if missing:
        raise NotReadyError(
            f"{chapters_text(len(missing)).capitalize()} not recorded yet, starting with "
            f"“{missing[0].title}”. Record them first, or name the chapters to export."
        )
    return [
        FinishedChapter(
            index=chapter.index,
            title=chapter.title,
            master=project.audio_path(chapter.index),
            duration_s=record.duration_s,
        )
        for chapter, record in records
        if record is not None
    ]


def _labelled(files: Iterable[Path], chapters: Sequence[int]) -> tuple[ExportedFile, ...]:
    """Say which chapter each file holds: with one file per chapter they are in order."""
    by_format: dict[str, list[Path]] = {}
    for file in files:
        by_format.setdefault(file.suffix.lower(), []).append(file)
    labelled = []
    for suffix, group in by_format.items():
        ordered = sorted(group, key=_by_name)
        single = suffix in _FORMATS and suffix != ".m4b" and len(ordered) == len(chapters)
        for position, file in enumerate(ordered):
            chapter = chapters[position] if single else None
            labelled.append(ExportedFile(name=file.name, chapter=chapter))
    return tuple(labelled)


def _remove_replaced(folder: Path, before: ExportRecord, after: ExportRecord) -> None:
    """Remove files of the last export that this one replaces under another name.

    Other formats stay: exporting an M4B is no reason to lose the MP3s.
    """
    written = {file.name for file in after.files}
    formats = {Path(name).suffix for name in written}
    for file in before.files:
        if file.name not in written and Path(file.name).suffix in formats:
            (folder / file.name).unlink(missing_ok=True)


def _credits(project: Project, chapters: Iterable[int], engine: str) -> str:
    metadata = project.book().metadata
    author = f" by {metadata.author}" if metadata.author else ""
    lines = [f"{metadata.title}{author}", f"Read by {engine}, produced with Recitara."]
    if metadata.source_url:
        lines.append(f"Text: {metadata.source_url}")
    records = [r for index in chapters if (r := project.render_record(index))]
    sounds = dict.fromkeys(credit for record in records for credit in record.credits)
    if sounds:
        lines += ["", "Sounds:", *(_credit(sound) for sound in sounds)]
    return "\n".join(lines)


def _credit(sound: SoundCredit) -> str:
    details = (sound.title, sound.author and f"by {sound.author}", sound.licence, sound.source_url)
    return "- " + ", ".join(part for part in details if part)
