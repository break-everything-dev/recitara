"""Base class of the engines that run in a worker."""

import base64
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

from recitara.contract.wording.format import join
from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineStatus
from recitara.extras import recitara_command
from recitara.internet import allow, how_to_go_online, is_offline
from recitara.ports import Progress
from recitara.tts.base import Engine
from recitara.tts.clips import to_clip
from recitara.tts.worker.environment import PrivateEnvironment
from recitara.tts.worker.host import Worker, WorkerCrashError

_GUESTS = Path(__file__).with_name("guests")
_SPEAK_TIMEOUT_S = 15 * 60
"""Generous: a slow computer without a graphics card may need minutes for a paragraph."""
_DOWNLOAD_TIMEOUT_S = 6 * 3600
_PROGRESS_EVERY_S = 2.0
_WEIGHTS = "https://huggingface.co"


class IsolatedEngine(Engine):
    """An engine whose packages and weights live in a folder of their own.

    A subclass names its requirements and comes with a script ``guests/<id>.py`` that
    defines ``download()`` and ``speak(...)``.
    """

    environment: PrivateEnvironment

    def __init__(self) -> None:
        super().__init__()
        self._worker = self._process(fetching=False)

    def _process(self, *, fetching: bool) -> Worker:
        return Worker(
            self.info.name,
            self.environment.python,
            _GUESTS / f"{self.info.id}.py",
            self.environment.variables(fetching=fetching),
            may_go_online=fetching,
        )

    def status(self) -> EngineStatus:
        """Available once the environment is complete and the weights have arrived."""
        if self.environment.ready and self._downloaded.exists():
            return EngineStatus(available=True, can_remove=True)
        if is_offline():
            return EngineStatus(
                available=False,
                reason=f"{self.info.name} is not installed, and Recitara is set to stay offline.",
                fix=how_to_go_online(),
            )
        return EngineStatus(
            available=False,
            reason=f"{self.info.name} is not installed. It needs about "
            f"{self.info.download_mb / 1000:.0f} GB of disk space. It is downloaded from "
            f"{join(self.info.hosts)}.",
            fix=recitara_command(f"engines install {self.info.id}"),
            can_install=True,
        )

    def install(self, progress: Progress) -> None:
        """Create the environment, then let the engine fetch its own weights into it."""
        self.environment.create(progress)
        if self._downloaded.exists():
            return
        allow(_WEIGHTS, f"download the voices of {self.info.name}")
        folder, expected = self.environment.folder, self.info.download_mb
        checked = 0.0

        def report() -> None:
            nonlocal checked
            if time.monotonic() - checked > _PROGRESS_EVERY_S:
                checked = time.monotonic()
                have = min(_megabytes(folder), expected)
                progress.update("download", have, expected, f"{have} of about {expected} MB")

        # A process of its own: the one that speaks is started without the internet.
        errand = self._process(fetching=True)
        try:
            errand.call(
                "download",
                self._download_params(),
                timeout_s=_DOWNLOAD_TIMEOUT_S,
                while_waiting=report,
            )
        finally:
            errand.close()
        self._downloaded.parent.mkdir(parents=True, exist_ok=True)
        self._downloaded.touch()

    def remove(self) -> None:
        """Delete the environment and the weights."""
        self.close()
        self.environment.delete()

    def _release(self) -> None:
        """Stop the process, which frees its memory."""
        self._worker.close()

    def _download_params(self) -> Mapping[str, Any]:
        """What the script's ``download`` needs to know."""
        return {}

    @property
    def _downloaded(self) -> Path:
        return self.environment.models / "recitara-complete"

    def _ask(self, method: str, params: Mapping[str, Any]) -> AudioClip:
        """Request audio. A process that dies gets one more chance with a clean slate."""
        self._require_available()
        try:
            reply = self._worker.call(method, params, timeout_s=_SPEAK_TIMEOUT_S)
        except WorkerCrashError:
            reply = self._worker.call(method, params, timeout_s=_SPEAK_TIMEOUT_S)
        samples = np.frombuffer(base64.b64decode(reply["audio"]), dtype="<f4")
        return to_clip(samples, int(reply["sample_rate"]))


def _megabytes(folder: Path) -> int:
    # Hugging Face keeps each file once under blobs/ and links to it from elsewhere.
    files = (path for path in folder.rglob("*") if path.is_file() and not path.is_symlink())
    return sum(path.stat().st_size for path in files) // 1_000_000
