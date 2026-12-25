"""The folder that holds all projects."""

import math
import shutil
import tempfile
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from pathlib import Path

from recitara.contract.errors import BrokenProjectError, NotFoundError
from recitara.domain.base import Model
from recitara.files import DELETING, exclusive, move_folder
from recitara.paths import projects_dir
from recitara.project.folder import MANIFEST, Migration, ModelCache, Project
from recitara.project.manifest import Manifest, now
from recitara.project.naming import first_free, is_slug, slugify

# One entry per released schema version that needs upgrading. Never remove one: projects
# are archives, and people come back to them after years.
MIGRATIONS: dict[int, Migration] = {}

TRASH_STAMP = "%Y%m%d-%H%M%S"
_DAY_S = 24 * 3600


class ListedProject(Model):
    """A project in the list: its manifest, or why it cannot be read."""

    id: str
    manifest: Manifest | None = None
    has_cover: bool = False
    problem: str = ""


class ProjectStore:
    """Finds, creates and discards projects. One folder per book."""

    def __init__(
        self,
        root: Path | None = None,
        *,
        trash: Path | None = None,
        migrations: dict[int, Migration] | None = None,
    ) -> None:
        self.root = root or projects_dir()
        self.trash_dir = trash or self.root.parent / "trash"
        self._migrations = MIGRATIONS if migrations is None else migrations
        self._cache = ModelCache()
        self._stamps: dict[str, tuple[tuple[int, int], datetime]] = {}

    def open(self, project_id: str) -> Project:
        """Return the project. Ids that are not plain names are treated as unknown."""
        root = self.root / project_id
        if not is_slug(project_id) or not root.is_dir():
            raise NotFoundError(f"There is no project “{project_id}”.")
        return self._project(root)

    def listed(self, project_id: str) -> ListedProject:
        """Return a project as in the list, even if it cannot be read."""
        return self._listed(self.open(project_id))

    def all(self) -> list[ListedProject]:
        """Return every project, last changed first. A broken one is listed as such."""
        if not self.root.is_dir():
            return []
        listed = [
            self._listed(self._project(folder))
            for folder in sorted(self.root.iterdir())
            if folder.is_dir() and is_slug(folder.name)
        ]
        # Broken projects come first: somebody has to notice them.
        return sorted(
            listed,
            key=lambda p: p.manifest.updated_at.timestamp() if p.manifest else math.inf,
            reverse=True,
        )

    def changed_at(self) -> dict[str, datetime]:
        """Return when each project last changed, whichever process changed it.

        Cheap enough to ask every second: a project is only read after it was written.
        """
        stamps = {}
        for manifest in self.root.glob(f"*/{MANIFEST}"):
            project_id = manifest.parent.name
            if not is_slug(project_id):
                continue
            try:
                info = manifest.stat()
            except OSError:
                continue  # It was moved away this very moment.
            stamp = (info.st_mtime_ns, info.st_ino)
            known = self._stamps.get(project_id)
            if known is None or known[0] != stamp:
                listed = self._listed(self._project(manifest.parent)).manifest
                written = datetime.fromtimestamp(info.st_mtime, UTC)
                known = (stamp, listed.updated_at if listed else written)
            stamps[project_id] = known
        self._stamps = stamps
        return {project_id: when for project_id, (_, when) in stamps.items()}

    def create(self, fill: Callable[[Project], Manifest]) -> Project:
        """Create a project. ``fill`` writes its files into a folder nobody sees yet.

        Only when ``fill`` has succeeded does the project appear under its final name, so
        there is no such thing as a half-created project.
        """
        self.root.mkdir(parents=True, exist_ok=True)
        self._remove_leftovers()
        staging = Path(tempfile.mkdtemp(prefix=".new-", dir=self.root))
        staging.chmod(0o755)  # mkdtemp makes it private, which would surprise on a shared disk
        try:
            draft = self._project(staging)
            manifest = fill(draft)
            with self._naming():
                slug = first_free(slugify(manifest.title), lambda n: (self.root / n).exists())
                draft.save_manifest(manifest.model_copy(update={"id": slug}))
                staging.rename(self.root / slug)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return self._project(self.root / slug)

    def discard(self, project_id: str) -> Path:
        """Move a project to the trash folder and return where it is now."""
        project = self.open(project_id)
        with project.working():
            pass  # Only to find out whether a job is using it.
        # The name says all there is to know: what it was called, and since when it is here.
        name = f"{project_id}-{now().strftime(TRASH_STAMP)}"
        target = self.trash_dir / first_free(name, lambda n: (self.trash_dir / n).exists())
        move_folder(project.root, target)
        return target

    def take_back(self, folder: Path, project_id: str) -> str:
        """Make a folder a project again, under its old id or the next one that is free."""
        with self._naming():
            free = first_free(slugify(project_id), lambda n: (self.root / n).exists())
            move_folder(folder, self.root / free)
        return free

    def _naming(self) -> AbstractContextManager[None]:
        """Hold this while choosing the id of a project, so that nobody else takes the same."""
        return exclusive(self.root / ".create.lock", wait_s=20, busy="Please try again.")

    def _remove_leftovers(self) -> None:
        """Delete what a crash in the middle of creating or moving a project left behind."""
        for folder in (*self.root.glob(".new-*"), *self.root.glob(f"{DELETING}*")):
            if time.time() - folder.stat().st_mtime > _DAY_S:
                shutil.rmtree(folder, ignore_errors=True)

    def _project(self, root: Path) -> Project:
        return Project(root, cache=self._cache, migrations=self._migrations)

    def _listed(self, project: Project) -> ListedProject:
        try:
            manifest = project.manifest()
        except BrokenProjectError as error:
            return ListedProject(id=project.id, problem=str(error))
        return ListedProject(id=project.id, manifest=manifest, has_cover=project.cover is not None)
