"""What the interfaces show: read-only summaries put together from the project files."""

from collections import Counter

from pydantic import AwareDatetime, Field

from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.report import ChapterReport, Verdict
from recitara.domain.settings import AudioFormat, ProductionSettings
from recitara.project.folder import Project
from recitara.project.manifest import AnalysisRecord, Manifest, Stages
from recitara.project.stages import has_current_speech, is_current, lines_to_check
from recitara.project.store import ListedProject


class ProjectSummary(Model):
    """One line in the list of projects."""

    id: str
    title: str
    author: str = ""
    words: int = 0
    chapters: int = 0
    duration_s: float = Field(default=0.0, description="Of what is recorded so far")
    lines_to_check: int = Field(default=0, description="Lines with an uncertain speaker")
    stages: Stages = Stages()
    updated_at: AwareDatetime | None = None
    has_cover: bool = False
    problem: str = Field(default="", description="Set if the project cannot be read")


class ProjectDetail(Model):
    """Everything about a project that fits on one page."""

    id: str
    metadata: BookMetadata
    settings: ProductionSettings
    stages: Stages
    engine: str = Field(description="The engine in use; empty while 'auto' is undecided")
    words: int
    chapters: int
    created_at: AwareDatetime
    updated_at: AwareDatetime
    has_cover: bool
    source_files: tuple[str, ...]
    passed_over: tuple[str, ...] = Field(description="Files that came along but are not books")
    warnings: tuple[str, ...] = Field(description="Doubts about how the book was read")
    output_folder: str = Field(description="Where finished files are, for people to find them")
    analysis: AnalysisRecord | None = None


class CheckCounts(Model):
    """How many lines of a chapter came through the checks."""

    passed: int = Field(default=0, description="Audible, and the words match the text")
    warnings: int = 0
    failed: int = 0
    accepted: int = Field(default=0, description="Doubtful, but somebody found them fine")
    skipped: int = Field(default=0, description="Words not compared, but nothing else wrong")


class ChapterInfo(Model):
    """One line in the list of chapters."""

    index: int
    title: str
    words: int
    has_script: bool
    has_audio: bool
    stale: bool = Field(description="There is audio, but something changed since")
    remix_only: bool = Field(description="Stale, but the voices are fine; takes seconds")
    duration_s: float | None
    excluded: bool
    lines_to_check: int = Field(description="Lines with an uncertain speaker, unconfirmed")
    checks: CheckCounts | None = Field(default=None, description="Unset without audio")


class OutputFile(Model):
    """A finished file."""

    name: str
    size: int = Field(description="Bytes")
    format: AudioFormat
    chapter: int | None = None


def summary(listed: ListedProject) -> ProjectSummary:
    """Summarise a project, readable or not."""
    manifest = listed.manifest
    if manifest is None:
        return ProjectSummary(id=listed.id, title=listed.id, problem=listed.problem)
    return ProjectSummary(
        id=listed.id,
        title=manifest.title,
        author=manifest.author,
        words=manifest.words,
        chapters=manifest.chapters,
        duration_s=manifest.duration_s,
        lines_to_check=manifest.lines_to_check,
        stages=manifest.stages,
        updated_at=manifest.updated_at,
        has_cover=listed.has_cover,
    )


def detail(project: Project, stages: Stages) -> ProjectDetail:
    """Describe a project."""
    manifest = project.manifest()
    book = project.book()
    sources = (p for p in sorted(project.source_dir.rglob("*")) if p.is_file())
    return ProjectDetail(
        id=project.id,
        metadata=book.metadata,
        settings=manifest.settings,
        stages=stages,
        engine=manifest.engine,
        words=book.word_count,
        chapters=len(book.chapters),
        created_at=manifest.created_at,
        updated_at=manifest.updated_at,
        has_cover=project.cover is not None,
        source_files=tuple(p.relative_to(project.source_dir).as_posix() for p in sources),
        passed_over=manifest.passed_over,
        warnings=book.warnings,
        output_folder=str(project.output_dir),
        analysis=manifest.analysis,
    )


def chapters(project: Project) -> list[ChapterInfo]:
    """Describe every chapter."""
    manifest = project.manifest()
    return [_chapter(project, manifest, index) for index in _indexes(project)]


def _indexes(project: Project) -> list[int]:
    return [chapter.index for chapter in project.book().chapters]


def _chapter(project: Project, manifest: Manifest, index: int) -> ChapterInfo:
    chapter = project.chapter(index)
    record = project.render_record(index)
    cast = project.cast()
    report = project.report(index)
    script = project.script(index)
    current = (
        record is not None
        and cast is not None
        and is_current(project, manifest, chapter, cast, record)
    )
    stale = record is not None and not current
    remix_only = (
        stale
        and record is not None
        and cast is not None
        and has_current_speech(project, manifest, chapter, cast, record)
    )
    return ChapterInfo(
        index=index,
        title=chapter.title,
        words=len(chapter.text.split()),
        has_script=script is not None,
        has_audio=record is not None,
        stale=stale,
        remix_only=remix_only,
        duration_s=record.duration_s if record else None,
        excluded=index in manifest.excluded,
        lines_to_check=lines_to_check(script) if script else 0,
        checks=count_checks(report) if record and report else None,
    )


def count_checks(report: ChapterReport) -> CheckCounts:
    """Count the lines of a chapter by outcome.

    A line that is merely audible has not passed: nobody has compared the words.
    """
    accepted = sum(c.accepted and c.verdict in {Verdict.WARN, Verdict.FAIL} for c in report.clips)
    counts = Counter(
        Verdict.SKIPPED
        if clip.verdict is Verdict.PASS and clip.transcript.verdict is Verdict.SKIPPED
        else clip.verdict
        for clip in report.clips
        if clip.needs_attention or clip.verdict in {Verdict.PASS, Verdict.SKIPPED}
    )
    return CheckCounts(
        passed=counts[Verdict.PASS],
        warnings=counts[Verdict.WARN],
        failed=counts[Verdict.FAIL],
        accepted=accepted,
        skipped=counts[Verdict.SKIPPED],
    )
