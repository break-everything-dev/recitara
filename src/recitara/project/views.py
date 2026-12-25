"""Puts together what the interfaces show, from the project files."""

from collections.abc import Callable

from recitara.contract.projects import (
    ChapterInfo,
    CheckCounts,
    ProjectDetail,
    ProjectSummary,
    Stages,
)
from recitara.domain.report import ChapterReport
from recitara.domain.settings import ProductionSettings
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.stages import has_current_speech, is_current, lines_to_check
from recitara.project.store import ListedProject

CanCatchUp = Callable[[ProductionSettings, ChapterReport | None], bool]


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
        left_out=len(manifest.excluded),
        duration_s=manifest.duration_s,
        lines_to_check=manifest.lines_to_check,
        stages=manifest.stages,
        updated_at=manifest.updated_at,
        has_cover=listed.has_cover,
    )


def detail(project: Project, stages: Stages, obstacle: str) -> ProjectDetail:
    """Describe a project. ``obstacle`` says why it cannot be recorded as it is, if so."""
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
        obstacle=obstacle,
        output_folder=str(project.output_dir),
        analysis=manifest.analysis,
    )


def chapters(project: Project, can_catch_up: CanCatchUp) -> list[ChapterInfo]:
    """Describe every chapter. ``can_catch_up`` knows whether a missed check can be made now."""
    manifest = project.manifest()
    return [_chapter(project, manifest, index, can_catch_up) for index in _indexes(project)]


def _indexes(project: Project) -> list[int]:
    return [chapter.index for chapter in project.book().chapters]


def _chapter(
    project: Project, manifest: Manifest, index: int, can_catch_up: CanCatchUp
) -> ChapterInfo:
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
        checks=CheckCounts.of(report) if record and report else None,
        waits_for_check=current and can_catch_up(manifest.settings, report),
    )
