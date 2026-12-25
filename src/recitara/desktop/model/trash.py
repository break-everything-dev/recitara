"""What the window says about books that were let go."""

from recitara.contract.trash import Trash, TrashedBook
from recitara.contract.wording.format import count, moment, size

FOR_GOOD = "This cannot be undone."


def without(trash: Trash, entry: str) -> Trash:
    """Return the trash after one book has left it."""
    left = tuple(book for book in trash.books if book.entry != entry)
    gone = sum(book.size for book in trash.books) - sum(book.size for book in left)
    return trash.model_copy(update={"books": left, "size": trash.size - gone})


def emptied(trash: Trash) -> Trash:
    """Return the trash with nothing in it."""
    return trash.model_copy(update={"books": (), "size": 0})


def label(trash: Trash | None) -> str:
    """Return what the way to the trash says: "Trash, 2 books". Nothing while there is none."""
    if trash is None or not trash.size:
        return ""
    return f"Trash, {count(len(trash.books), 'book')}" if trash.books else "Trash"


def before_trashing(title: str, trash: Trash | None) -> str:
    """Say what happens to a book, where it goes, and that this frees no space yet."""
    folder = f", the folder {trash.folder}" if trash else ""
    return (
        f"“{title}”, its cast and its recordings go to Recitara’s own trash{folder}. You can "
        "take the book back at any time. The space on the disk is free only once you empty the "
        "trash. Files you saved elsewhere stay where they are."
    )


def about(trash: Trash) -> str:
    """Say what the trash is, how much is in it, and what that means for the disk."""
    if not trash.size:
        return "The trash is empty."
    if not trash.books:
        return (
            f"There is no book in the trash, but {size(trash.size)} of files that could not be "
            "deleted before. Empty the trash to try it again."
        )
    return (
        f"{count(len(trash.books), 'book')}, {size(trash.size)}, in {trash.folder}. This is "
        "Recitara’s own trash and not that of your system. Nothing in it is deleted by itself, "
        "and the space on the disk is free only once you delete it here."
    )


def describe(book: TrashedBook) -> str:
    """Return "Removed 24 Dec 2026, 18:45. 1.4 GB"."""
    return f"Removed {moment(book.discarded_at)}. {size(book.size)}"


def before_deleting(book: TrashedBook) -> str:
    """Say what deleting one book for good means."""
    return (
        f"The text, the cast, the recordings and the finished files of “{book.title}” in the "
        f"trash are deleted, and {size(book.size)} on the disk are free again. {FOR_GOOD}"
    )


def before_emptying(trash: Trash) -> str:
    """Say what deleting everything means."""
    what = f"{count(len(trash.books), 'book')} with cast, recordings and finished files"
    if not trash.books:
        what = "What is left in the trash"
    verb = "is" if len(trash.books) < 2 else "are"
    return (
        f"{what} {verb} deleted for good, and {size(trash.size)} on the disk are free again. "
        f"{FOR_GOOD} Files you saved elsewhere stay where they are."
    )
