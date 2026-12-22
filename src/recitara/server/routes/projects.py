"""Projects and their chapters."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import Json

from recitara.domain.book import Chapter, Omission
from recitara.ingest import IngestOptions
from recitara.project.errors import InvalidChangeError, NotFoundError
from recitara.project.views import ChapterInfo, ProjectDetail, ProjectSummary
from recitara.server.deps import ChapterIndex, StudioDep, media
from recitara.server.schemas import (
    ChapterPatch,
    GutenbergRequest,
    ProjectPatch,
    Pronunciations,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("")
def list_projects(studio: StudioDep) -> list[ProjectSummary]:
    """List all projects, last changed first. Unreadable ones have a `problem`."""
    return studio.details.all()


@router.post("", status_code=201)
def create_project(
    studio: StudioDep,
    files: Annotated[list[UploadFile], File(description="A book, or one file per chapter")],
    relative_paths: Annotated[
        list[str] | None,
        Form(description="For folders: the path of each file, in the same order as `files`"),
    ] = None,
    options: Annotated[
        Json[IngestOptions] | None, Form(description="`IngestOptions` as JSON")
    ] = None,
) -> ProjectDetail:
    """Create a project from uploaded files.

    In a folder, files that are not books are left out and listed in `passed_over`.
    """
    names = relative_paths or [file.filename or "" for file in files]
    if len(names) != len(files):
        raise InvalidChangeError("There has to be one relative path for each file.")
    uploads = [(name, file.file) for name, file in zip(names, files, strict=True)]
    return studio.details.get(studio.intake.from_uploads(uploads, options).id)


@router.post("/from-gutenberg", status_code=201)
def create_project_from_gutenberg(studio: StudioDep, request: GutenbergRequest) -> ProjectDetail:
    """Create a project from a Project Gutenberg book number."""
    return studio.details.get(studio.intake.from_gutenberg(request.ebook_id).id)


@router.get("/{project_id}")
def get_project(studio: StudioDep, project_id: str) -> ProjectDetail:
    """Describe a project."""
    return studio.details.get(project_id)


@router.patch("/{project_id}")
def update_project(studio: StudioDep, project_id: str, patch: ProjectPatch) -> ProjectDetail:
    """Change metadata or settings. Fields left out, at any depth, stay as they are."""
    given = patch.model_dump(mode="json", exclude_unset=True, exclude_none=True)
    return studio.details.update(
        project_id, metadata=given.get("metadata"), settings=given.get("settings")
    )


@router.delete("/{project_id}", status_code=204)
def discard_project(studio: StudioDep, project_id: str) -> None:
    """Move a project to the trash folder. Nothing is deleted."""
    studio.details.discard(project_id)


@router.put("/{project_id}/cover", status_code=204)
def set_cover(studio: StudioDep, project_id: str, file: UploadFile) -> None:
    """Set the cover: a JPEG or PNG image."""
    studio.details.set_cover(project_id, file.file.read())


@router.get(
    "/{project_id}/cover",
    response_class=FileResponse,
    responses=media("image/jpeg", "image/png"),
)
def get_cover(studio: StudioDep, project_id: str) -> Response:
    """Return the cover image."""
    cover = studio.store.open(project_id).cover
    if cover is None:
        raise NotFoundError("This book has no cover.")
    return FileResponse(cover, headers={"Cache-Control": "no-cache"})


@router.get("/{project_id}/chapters")
def list_chapters(studio: StudioDep, project_id: str) -> list[ChapterInfo]:
    """List the chapters and how far each one is."""
    return studio.details.chapters(project_id)


@router.get("/{project_id}/chapters/{n}")
def get_chapter(studio: StudioDep, project_id: str, index: ChapterIndex) -> Chapter:
    """Return the text of a chapter."""
    return studio.store.open(project_id).chapter(index)


@router.patch("/{project_id}/chapters/{n}")
def update_chapter(
    studio: StudioDep, project_id: str, index: ChapterIndex, patch: ChapterPatch
) -> ChapterInfo:
    """Rename a chapter or leave it out. The text, heading included, does not change."""
    return studio.details.update_chapter(
        project_id, index, title=patch.title, excluded=patch.excluded
    )


@router.get("/{project_id}/omissions")
def list_omissions(studio: StudioDep, project_id: str) -> list[Omission]:
    """List all text that will not be read aloud, and why."""
    return studio.details.omissions(project_id)


@router.get("/{project_id}/pronunciations")
def get_pronunciations(studio: StudioDep, project_id: str) -> Pronunciations:
    """Return the project's own pronunciations."""
    return Pronunciations(entries=studio.store.open(project_id).manifest().pronunciations)


@router.put("/{project_id}/pronunciations")
def set_pronunciations(
    studio: StudioDep, project_id: str, pronunciations: Pronunciations
) -> Pronunciations:
    """Replace the project's own pronunciations."""
    stored = studio.details.set_pronunciations(project_id, pronunciations.entries)
    return Pronunciations(entries=stored)
