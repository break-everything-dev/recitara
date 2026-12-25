"""Books that were let go."""

from fastapi import APIRouter

from recitara.contract.projects import ProjectSummary
from recitara.contract.trash import Trash, TrashedBook
from recitara.service.deps import StudioDep

router = APIRouter(prefix="/trash", tags=["trash"])


@router.get("")
def list_trash(studio: StudioDep) -> Trash:
    """List the books in the trash, the latest first, and how much space they take."""
    return studio.trash.contents()


@router.delete("")
def empty_trash(studio: StudioDep) -> Trash:
    """Delete everything in the trash for good. Returns what is left, which is nothing."""
    return studio.trash.empty()


@router.get("/{entry}")
def get_trashed(studio: StudioDep, entry: str) -> TrashedBook:
    """Describe one book in the trash."""
    return studio.trash.get(entry)


@router.delete("/{entry}")
def delete_trashed(studio: StudioDep, entry: str) -> Trash:
    """Delete one book in the trash for good. Returns what is left."""
    return studio.trash.empty(entry)


@router.post("/{entry}/restore")
def restore_trashed(studio: StudioDep, entry: str) -> ProjectSummary:
    """Put a book back. Its id may be another one, if the old one is taken by now."""
    return studio.trash.restore(entry)
