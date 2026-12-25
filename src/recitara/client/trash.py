"""Books that were let go."""

from urllib.parse import unquote

from recitara.client.calls import Calls, at
from recitara.contract.projects import ProjectSummary
from recitara.contract.trash import Trash, TrashedBook


class TrashCalls(Calls):
    """``/api/trash``."""

    def discard_project(self, project: str) -> TrashedBook:
        """Move a project to the trash. Return where it is and how much space it takes."""
        answer = self._ask("DELETE", at("projects", project))
        entry = unquote(answer.headers["Location"].rpartition("/")[2])
        return self._get(TrashedBook, at("trash", entry))

    def trash(self) -> Trash:
        """List the books in the trash, the latest first."""
        return self._get(Trash, at("trash"))

    def restore_project(self, entry: str) -> ProjectSummary:
        """Put a book back, by its ``entry`` in the trash. Its id may have changed."""
        return self._send("POST", ProjectSummary, at("trash", entry, "restore"))

    def empty_trash(self, entry: str | None = None) -> Trash:
        """Delete everything in the trash for good, or one book. Return what is left."""
        return self._send("DELETE", Trash, at("trash", entry) if entry else at("trash"))
