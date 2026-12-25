"""In-process engines: a Python package plus model files in the shared models folder."""

from abc import abstractmethod
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from recitara.contract.downloads import megabytes
from recitara.contract.wording.format import join
from recitara.domain.engine import EngineStatus
from recitara.extras import install_command, recitara_command
from recitara.fetch import fetch
from recitara.internet import how_to_go_online, is_offline
from recitara.paths import models_dir
from recitara.ports import EngineUnavailableError, Progress
from recitara.tts.base import Engine


@dataclass(frozen=True, slots=True)
class ModelFile:
    """One downloadable file, pinned to the exact version we tested."""

    name: str
    url: str
    sha256: str

    @property
    def path(self) -> Path:
        """Where it lives once downloaded."""
        return models_dir() / self.name


class DownloadedEngine(Engine):
    """An engine that is ready once a package is importable and its files are there."""

    package: str
    """Import name, e.g. ``kokoro_onnx``."""
    files: tuple[ModelFile, ...]
    essential: tuple[ModelFile, ...] = ()
    """The files it can speak with. Empty: all of them."""
    extra = ""
    """The extra that brings the package, if it is not called like the engine."""

    def status(self) -> EngineStatus:
        """Check for the package and the files without loading either."""
        if find_spec(self.package) is None:
            return EngineStatus(
                available=False,
                reason=f"The {self.info.name} package is not installed.",
                fix=f"{install_command(self.extra or self.info.id)} && {self._download_command}",
            )
        if not all(file.path.exists() for file in self.essential or self.files):
            if is_offline():
                return EngineStatus(
                    available=False,
                    reason=f"The {self.info.name} voices are not on this computer, and Recitara "
                    "is set to stay offline.",
                    fix=how_to_go_online(),
                )
            return EngineStatus(
                available=False,
                reason=f"The {self.info.name} voices have not been downloaded "
                f"({megabytes(self.info.download_mb)} from {join(self.info.hosts)}).",
                fix=self._download_command,
                can_install=True,
                fetched_when_needed=True,
            )
        return EngineStatus(available=True, can_remove=True)

    def install(self, progress: Progress) -> None:
        """Download the model files. The package itself is the user's to install."""
        if find_spec(self.package) is None:
            raise EngineUnavailableError(
                f"{self.info.name} needs a Python package first. "
                f"Run: {install_command(self.extra or self.info.id)}"
            )
        for file in self.files:
            fetch(
                file.url,
                file.path,
                sha256=file.sha256,
                progress=progress,
                what=f"the voices of {self.info.name}",
            )

    def remove(self) -> None:
        """Delete the model files."""
        self.close()
        for file in self.files:
            file.path.unlink(missing_ok=True)

    @property
    def _download_command(self) -> str:
        return recitara_command(f"engines install {self.info.id}")

    @abstractmethod
    def _release(self) -> None:
        """Forget the loaded model."""
