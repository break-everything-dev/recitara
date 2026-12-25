"""The long jobs of a project and what comes out of them."""

from typing import Annotated

from fastapi import APIRouter, Query

from recitara.contract.downloads import Announcement
from recitara.contract.errors import NotFoundError
from recitara.contract.jobs import Job, JobKind
from recitara.contract.projects import LocalFile, OutputFile, TimelineEntry
from recitara.contract.requests import (
    AcceptRequest,
    AnalyseRequest,
    ExportRequest,
    MakeRequest,
    RenderRequest,
)
from recitara.domain.report import ChapterReport
from recitara.project.studio import Studio
from recitara.project.waiting import Lane
from recitara.service.deps import ChapterIndex, RunnerDep, StudioDep, local_file, usable_folder

router = APIRouter(prefix="/projects/{project_id}", tags=["production"])

_NO_AUDIO = "This chapter has not been recorded yet."


@router.post("/analyse", status_code=202)
def analyse_project(
    studio: StudioDep, runner: RunnerDep, project_id: str, request: AnalyseRequest | None = None
) -> Job:
    """Start finding out who speaks, how, and what is heard."""
    request = request or AnalyseRequest()
    studio.store.open(project_id)
    return runner.submit(
        JobKind.ANALYSE,
        project_id,
        lambda progress: studio.reading.analyse(
            project_id,
            provider=request.provider,
            model=request.model,
            chapters=request.chapters,
            progress=progress,
        ),
        request=request.model_dump_json(),
        lane=_lane(studio, request.provider, JobKind.ANALYSE),
    )


@router.post("/render", status_code=202)
def render_project(
    studio: StudioDep, runner: RunnerDep, project_id: str, request: RenderRequest | None = None
) -> Job:
    """Start recording. Chapters that are up to date are skipped."""
    request = request or RenderRequest()
    studio.store.open(project_id)
    return runner.submit(
        JobKind.RENDER,
        project_id,
        lambda progress: studio.production.render(
            project_id, chapters=request.chapters, force=request.force, progress=progress
        ),
        request=request.model_dump_json(),
    )


@router.get("/downloads")
def announce_downloads(
    studio: StudioDep,
    project_id: str,
    work: JobKind = JobKind.MAKE,
    provider: str = "",
    model: str = "",
    chapters: Annotated[list[int] | None, Query()] = None,
    force: bool = False,
) -> Announcement:
    """Say what a job would fetch from the internet, and what it would go without."""
    return studio.making.will_fetch(
        project_id, work, provider=provider, model=model, chapters=chapters, force=force
    )


@router.get("/reports/{n}")
def get_report(studio: StudioDep, project_id: str, index: ChapterIndex) -> ChapterReport:
    """Return what the checks found in a chapter."""
    report = studio.store.open(project_id).report(index)
    if report is None:
        raise NotFoundError(_NO_AUDIO)
    return report


@router.post("/reports/{n}/accept")
def accept_line(
    studio: StudioDep, project_id: str, index: ChapterIndex, request: AcceptRequest
) -> ChapterReport:
    """Note that a doubtful line sounds fine. It then no longer asks for attention."""
    return studio.checks.accept(project_id, index, request.utterance_id, accepted=request.accepted)


@router.get("/timeline/{n}")
def get_timeline(studio: StudioDep, project_id: str, index: ChapterIndex) -> list[TimelineEntry]:
    """Return when each line of a chapter is heard, to follow along with the text."""
    record = studio.store.open(project_id).render_record(index)
    if record is None:
        raise NotFoundError(_NO_AUDIO)
    return list(record.timeline)


@router.get("/audio/{n}")
def get_audio(studio: StudioDep, project_id: str, index: ChapterIndex) -> LocalFile:
    """Say where the finished chapter is: a FLAC file."""
    path = studio.store.open(project_id).audio_path(index)
    if not path.exists():
        raise NotFoundError(_NO_AUDIO)
    return local_file(path)


@router.post("/export", status_code=202)
def export_project(
    studio: StudioDep, runner: RunnerDep, project_id: str, request: ExportRequest | None = None
) -> Job:
    """Start writing the files to take away."""
    request = request or ExportRequest()
    folder = usable_folder(request.folder)
    studio.store.open(project_id)
    return runner.submit(
        JobKind.EXPORT,
        project_id,
        lambda progress: studio.publishing.export(
            project_id,
            output=request.output,
            chapters=request.chapters,
            out_dir=folder,
            progress=progress,
        ),
        request=request.model_dump_json(),
        lane=Lane.MOMENT,
    )


@router.post("/make", status_code=202)
def make_project(
    studio: StudioDep, runner: RunnerDep, project_id: str, request: MakeRequest | None = None
) -> Job:
    """Start going the whole way: read, record and write what is missing or out of date."""
    request = request or MakeRequest()
    folder = usable_folder(request.folder)
    studio.making.check_ready(project_id)
    first = studio.making.begins_with(
        project_id,
        provider=request.provider,
        model=request.model,
        chapters=request.chapters,
        force=request.force,
    )
    return runner.submit(
        JobKind.MAKE,
        project_id,
        lambda progress: studio.making.make(
            project_id,
            provider=request.provider,
            model=request.model,
            chapters=request.chapters,
            folder=folder,
            force=request.force,
            progress=progress,
        ),
        request=request.model_dump_json(),
        lane=_lane(studio, request.provider, first),
    )


@router.get("/output")
def list_output(studio: StudioDep, project_id: str) -> list[OutputFile]:
    """List the finished files."""
    return studio.publishing.files(project_id)


def _lane(studio: Studio, provider: str, first: JobKind) -> Lane:
    """Say what a job needs, by the step it begins with."""
    if first is JobKind.EXPORT:
        return Lane.MOMENT
    if first is JobKind.ANALYSE and studio.reading.is_by_hand(provider):
        return Lane.PERSON
    return Lane.MACHINE
