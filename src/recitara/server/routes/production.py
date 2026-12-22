"""The long jobs of a project and what comes out of them."""

from typing import Annotated

from fastapi import APIRouter, Query, Response
from fastapi.responses import FileResponse

from recitara.domain.report import ChapterReport
from recitara.domain.settings import OutputSettings
from recitara.project.errors import NotFoundError
from recitara.project.jobs import Job, JobKind
from recitara.project.views import OutputFile
from recitara.render import TimelineEntry
from recitara.server.deps import ChapterIndex, RunnerDep, StudioDep, media
from recitara.server.schemas import AnalyseRequest, RenderRequest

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


@router.get("/reports/{n}")
def get_report(studio: StudioDep, project_id: str, index: ChapterIndex) -> ChapterReport:
    """Return what the checks found in a chapter."""
    report = studio.store.open(project_id).report(index)
    if report is None:
        raise NotFoundError(_NO_AUDIO)
    return report


@router.get("/timeline/{n}")
def get_timeline(studio: StudioDep, project_id: str, index: ChapterIndex) -> list[TimelineEntry]:
    """Return when each line of a chapter is heard, to follow along with the text."""
    record = studio.store.open(project_id).render_record(index)
    if record is None:
        raise NotFoundError(_NO_AUDIO)
    return list(record.timeline)


@router.get("/audio/{n}", response_class=FileResponse, responses=media("audio/flac"))
def get_audio(studio: StudioDep, project_id: str, index: ChapterIndex) -> Response:
    """Return the finished chapter. Range requests are supported, so players can jump."""
    path = studio.store.open(project_id).audio_path(index)
    if not path.exists():
        raise NotFoundError(_NO_AUDIO)
    # Not kept without asking: the next recording has the same address.
    return FileResponse(path, media_type="audio/flac", headers={"Cache-Control": "no-cache"})


@router.post("/export", status_code=202)
def export_project(
    studio: StudioDep,
    runner: RunnerDep,
    project_id: str,
    output: OutputSettings | None = None,
    chapters: Annotated[
        list[int] | None,
        Query(description="Indexes. Unset means the whole book, which must then be complete"),
    ] = None,
) -> Job:
    """Start writing the files to take away. A body becomes the project's output setting."""
    studio.store.open(project_id)
    return runner.submit(
        JobKind.EXPORT,
        project_id,
        lambda progress: studio.publishing.export(
            project_id, output=output, chapters=chapters, progress=progress
        ),
        request=f"{output!r} {chapters}",
    )


@router.get("/output")
def list_output(studio: StudioDep, project_id: str) -> list[OutputFile]:
    """List the finished files."""
    return studio.publishing.files(project_id)


@router.get("/output/{name}", response_class=FileResponse, responses=media("audio/*"))
def get_output(studio: StudioDep, project_id: str, name: str) -> Response:
    """Download a finished file."""
    return FileResponse(studio.publishing.file(project_id, name), filename=name)
