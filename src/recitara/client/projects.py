"""Projects and their chapters."""

from collections.abc import Iterable
from pathlib import Path

from recitara.client.calls import Calls, at
from recitara.contract.projects import (
    ChapterInfo,
    IngestOptions,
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


def whole(path: Path | str) -> str:
    """Return a path that means the same in the service, which runs in another folder."""
    return str(Path(path).absolute())


class ProjectCalls(Calls):
    """``/api/projects``."""

    def projects(self) -> list[ProjectSummary]:
        """List all projects, last changed first. Unreadable ones have a ``problem``."""
        return self._get(list[ProjectSummary], at("projects"))

    def create_project(
        self,
        paths: Iterable[Path | str],
        options: IngestOptions | None = None,
        *,
        reuse: bool = False,
    ) -> NewProject:
        """Create a project from files or folders. ``reuse`` finds that of an earlier time."""
        request = NewProjectRequest(
            paths=tuple(whole(path) for path in paths),
            options=options or IngestOptions(),
            reuse=reuse,
        )
        return self._send("POST", NewProject, at("projects"), request)

    def create_project_from_gutenberg(
        self, ebook_id: int, options: IngestOptions | None = None, *, reuse: bool = False
    ) -> NewProject:
        """Create a project from a Project Gutenberg book number."""
        request = GutenbergRequest(
            ebook_id=ebook_id, options=options or IngestOptions(), reuse=reuse
        )
        return self._send("POST", NewProject, at("projects", "from-gutenberg"), request)

    def project(self, project: str) -> ProjectDetail:
        """Describe a project."""
        return self._get(ProjectDetail, at("projects", project))

    def update_project(self, project: str, patch: ProjectPatch) -> ProjectDetail:
        """Change metadata or settings. What was not set in ``patch``, at any depth, stays."""
        return self._send("PATCH", ProjectDetail, at("projects", project), patch)

    def discard_project(self, project: str) -> None:
        """Move a project to the trash folder."""
        self._ask("DELETE", at("projects", project))

    def cover(self, project: str) -> LocalFile:
        """Say where the cover image is."""
        return self._get(LocalFile, at("projects", project, "cover"))

    def set_cover(self, project: str, image: Path | str) -> None:
        """Set the cover from a JPEG or PNG file."""
        self._ask("PUT", at("projects", project, "cover"), body=FileRequest(path=whole(image)))

    def chapters(self, project: str) -> list[ChapterInfo]:
        """List the chapters and how far each one is."""
        return self._get(list[ChapterInfo], at("projects", project, "chapters"))

    def chapter(self, project: str, chapter: int) -> Chapter:
        """Return the text of a chapter."""
        return self._get(Chapter, at("projects", project, "chapters", chapter))

    def update_chapter(self, project: str, chapter: int, patch: ChapterPatch) -> ChapterInfo:
        """Rename a chapter or leave it out."""
        return self._send("PATCH", ChapterInfo, at("projects", project, "chapters", chapter), patch)

    def omissions(self, project: str) -> list[Omission]:
        """List all text that will not be read aloud, and why."""
        return self._get(list[Omission], at("projects", project, "omissions"))

    def pronunciations(self, project: str) -> dict[str, str]:
        """Return how names are said."""
        path = at("projects", project, "pronunciations")
        return self._get(Pronunciations, path).entries

    def set_pronunciations(self, project: str, entries: dict[str, str]) -> dict[str, str]:
        """Replace how names are said."""
        path = at("projects", project, "pronunciations")
        return self._send("PUT", Pronunciations, path, Pronunciations(entries=entries)).entries
