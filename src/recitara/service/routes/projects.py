"""Projects and their chapters."""

from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Response

from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.projects import (
    ChapterInfo,
    LocalFile,
    NewProject,
    ProjectDetail,
    ProjectSummary,
    Pronunciations,
)
from recitara.contract.requests import (
    ChapterPatch,
    FileRequest,
    GutenbergRequest,
    NewProjectRequest,
    ProjectPatch,
)
from recitara.domain.book import Chapter, Omission
from recitara.project.studio import Studio
from recitara.service.deps import ChapterIndex, StudioDep, local_file

router = APIRouter(prefix="/projects", tags=["projects"])

_KNOWN: dict[int | str, dict[str, Any]] = {
    200: {"model": NewProject, "description": "The project that was there already"}
}


@router.get("")
def list_projects(studio: StudioDep) -> list[ProjectSummary]:
    """List all projects, last changed first. Unreadable ones have a `problem`."""
    return studio.details.all()


@router.post("", status_code=201, responses=_KNOWN)
def create_project(studio: StudioDep, response: Response, request: NewProjectRequest) -> NewProject:
    """Create a project from files or folders on this computer, which are copied.

    In a folder, files that are not books are left out and listed in `passed_over`.
    """
    paths = [Path(path) for path in request.paths]
    if not all(path.is_absolute() for path in paths):
        raise InvalidChangeError("The service needs whole paths, starting at the root.")
    if request.reuse and (known := studio.intake.find_same(paths, request.options)):
        return _known(studio, response, known.id)
    created = studio.intake.from_paths(paths, request.options)
    return NewProject(project=studio.details.get(created.id), known=False)


@router.post("/from-gutenberg", status_code=201, responses=_KNOWN)
def create_project_from_gutenberg(
    studio: StudioDep, response: Response, request: GutenbergRequest
) -> NewProject:
    """Create a project from a Project Gutenberg book number."""
    number = request.ebook_id
    if request.reuse and (known := studio.intake.find_same(number, request.options)):
        return _known(studio, response, known.id)
    created = studio.intake.from_gutenberg(number, request.options)
    return NewProject(project=studio.details.get(created.id), known=False)


def _known(studio: Studio, response: Response, project_id: str) -> NewProject:
    response.status_code = 200
    return NewProject(project=studio.details.get(project_id), known=True)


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
def discard_project(studio: StudioDep, response: Response, project_id: str) -> None:
    """Move a project to the trash. Nothing is deleted; `Location` leads to it there."""
    response.headers["Location"] = f"/api/trash/{quote(studio.trash.discard(project_id).entry)}"


@router.put("/{project_id}/cover", status_code=204)
def set_cover(studio: StudioDep, project_id: str, request: FileRequest) -> None:
    """Set the cover: a JPEG or PNG image, which is copied."""
    file = Path(request.path)
    if not file.is_file():
        raise NotFoundError(f"There is no file {file}.")
    studio.details.set_cover(project_id, file.read_bytes())


@router.get("/{project_id}/cover")
def get_cover(studio: StudioDep, project_id: str) -> LocalFile:
    """Say where the cover image is."""
    cover = studio.store.open(project_id).cover
    if cover is None:
        raise NotFoundError("This book has no cover.")
    return local_file(cover)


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
