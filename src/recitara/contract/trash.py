"""Books that were let go but are still there."""

from pydantic import AwareDatetime, Field

from recitara.contract.errors import NotFoundError
from recitara.domain.base import Model
from recitara.ports import RecitaraError


class TrashedBook(Model):
    """One book in the trash. Nothing deletes it but the user."""

    entry: str = Field(description="Its name in the trash; the same book can be there twice")
    project: str = Field(description="The id it had. It gets it back if that is still free")
    title: str
    author: str = ""
    discarded_at: AwareDatetime
    size: int = Field(description="Bytes it still takes on the disk")
    path: str


class Trash(Model):
    """Everything in the trash."""

    folder: str = Field(description="Where it is. It is not the trash of the system")
    size: int = Field(description="Bytes that emptying it would free")
    books: tuple[TrashedBook, ...] = Field(description="The latest first")

    def find(self, name: str) -> TrashedBook:
        """Return the book somebody means by its name in the trash, its id or its title."""
        meant = [b for b in self.books if b.entry == name]
        meant = meant or [b for b in self.books if b.project == name]
        meant = meant or [b for b in self.books if b.title.casefold() == name.casefold()]
        if not meant:
            raise NotFoundError(f"There is no book “{name}” in the trash.")
        if len(meant) > 1:
            named = ", ".join(book.entry for book in meant)
            raise RecitaraError(f"Which one? {named}.")
        return meant[0]
