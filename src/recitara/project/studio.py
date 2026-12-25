"""The one object behind both the background service and the command line."""

from recitara.project.casts import Casts
from recitara.project.checks import Checks
from recitara.project.checkup import Checkup
from recitara.project.config import ConfigStore
from recitara.project.details import Details
from recitara.project.downloads import Downloads
from recitara.project.intake import Intake
from recitara.project.listening import Listening
from recitara.project.making import Making
from recitara.project.newcomers import Newcomers
from recitara.project.production import Production
from recitara.project.publishing import Publishing
from recitara.project.reading import Reading
from recitara.project.scripts import Scripts
from recitara.project.services import Services
from recitara.project.sounds import Sounds
from recitara.project.store import ProjectStore
from recitara.project.toolbox import Toolbox
from recitara.project.trash import Trashcan
from recitara.project.words import Words
from recitara.project.workspace import Workspace


class Studio:
    """Every use case, grouped by what it is about.

    It may be used from several threads. ``tools`` replaces the feature packages in tests.
    """

    def __init__(
        self,
        store: ProjectStore | None = None,
        config: ConfigStore | None = None,
        tools: Toolbox | None = None,
    ) -> None:
        self.store = store or ProjectStore()
        self.config = config or ConfigStore()
        self._workspace = Workspace(self.store, self.config, tools or Toolbox())
        self.casts = Casts(self._workspace)
        self.intake = Intake(self._workspace)
        self.details = Details(self._workspace, self.casts)
        self.trash = Trashcan(self._workspace)
        self.words = Words(self._workspace)
        self.reading = Reading(self._workspace, self.casts, self.words)
        self.scripts = Scripts(self._workspace)
        self.newcomers = Newcomers(self._workspace, self.casts, self.scripts)
        self.sounds = Sounds(self._workspace)
        self.checks = Checks(self._workspace)
        self.production = Production(self._workspace, self.casts, self.words)
        self.listening = Listening(self._workspace, self.casts, self.words)
        self.publishing = Publishing(self._workspace)
        self.downloads = Downloads(self._workspace, self.production)
        self.making = Making(
            self._workspace, self.reading, self.production, self.publishing, self.downloads
        )
        self.services = Services(self._workspace)
        self.checkup = Checkup(self.services, self.details)

    def release_unused(self) -> None:
        """Free the memory of models nobody needs right now."""
        self._workspace.release_unused()

    def close(self) -> None:
        """Release models and helper processes."""
        self._workspace.close()
