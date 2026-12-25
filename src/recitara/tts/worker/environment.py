"""Private Python environments for engines that would quarrel with ours over versions."""

import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from recitara.internet import OFFLINE_SWITCHES, allow
from recitara.paths import engines_dir
from recitara.ports import Progress, RecitaraError

_PYTHON = "3.12"
"""All engines offer wheels for it. Used when uv, which can fetch it, is available."""
_PACKAGES = "https://pypi.org"


class InstallError(RecitaraError):
    """An engine could not be installed."""


@dataclass(frozen=True, slots=True)
class PrivateEnvironment:
    """One folder per engine: ``env`` holds the packages, ``models`` the weights."""

    engine: str
    requirements: tuple[str, ...]
    cuda: str = "auto"
    """PyTorch build for NVIDIA cards, for engines pinned to an old PyTorch: ``cu124``."""

    @property
    def folder(self) -> Path:
        """Deleting this folder removes the engine."""
        return engines_dir() / self.engine

    @property
    def models(self) -> Path:
        """Where the engine keeps its weights."""
        return self.folder / "models"

    @property
    def python(self) -> Path:
        """The interpreter to run the engine with."""
        return _executable(self.folder / "env", "python")

    @property
    def ready(self) -> bool:
        """True once this exact set of requirements has been installed completely."""
        marker = self._marker
        return marker.exists() and marker.read_text(encoding="utf-8") == self._fingerprint

    def variables(self, *, fetching: bool = False) -> dict[str, str]:
        """Process environment: ours, minus Python's, with downloads kept in the folder.

        Unless it is ``fetching``, the process has no business on the internet, whatever the
        user has set: all it needs came with the installation.
        """
        keep = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
        return {**keep, "HF_HOME": str(self.models), **({} if fetching else OFFLINE_SWITCHES)}

    def create(self, progress: Progress) -> None:
        """Install the packages, or do nothing if they are already there."""
        if self.ready:
            return
        allow(_PACKAGES, f"install {self.engine}")
        env = self.folder / "env"
        shutil.rmtree(env, ignore_errors=True)
        self.folder.mkdir(parents=True, exist_ok=True)
        try:
            uv = shutil.which("uv")
            if uv:
                self._run([uv, "venv", "--python", _PYTHON, str(env)], progress)
            else:
                self._run([sys.executable, "-m", "venv", str(env)], progress)
                self._run([str(self.python), "-m", "pip", "install", "uv"], progress)
                uv = str(_executable(env, "uv"))
            build = self.cuda if shutil.which("nvidia-smi") else "cpu"
            install = [uv, "pip", "install", "--python", str(self.python)]
            self._run([*install, "--torch-backend", build, *self.requirements], progress)
        except BaseException:
            shutil.rmtree(env, ignore_errors=True)  # half an environment only confuses
            raise
        self._marker.write_text(self._fingerprint, encoding="utf-8")

    def delete(self) -> None:
        """Remove packages and weights."""
        if self.folder.exists():
            shutil.rmtree(self.folder)

    @property
    def _marker(self) -> Path:
        return self.folder / "env" / "recitara-installed"

    @property
    def _fingerprint(self) -> str:
        return hashlib.sha256("\n".join(self.requirements).encode()).hexdigest()

    def _run(self, command: Sequence[str], progress: Progress) -> None:
        """Run an installation step, passing on what it says and stopping if asked to."""
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**self.variables(fetching=True), "UV_NO_PROGRESS": "1"},
        )
        lines: deque[str] = deque(["Preparing"], maxlen=15)
        assert process.stdout is not None
        output = process.stdout
        reader = threading.Thread(target=lambda: lines.extend(map(str.strip, output)), daemon=True)
        reader.start()
        try:
            while process.poll() is None:
                progress.update("install", 0, 1, lines[-1])
                time.sleep(0.5)
        except BaseException:
            process.kill()
            process.wait()
            raise
        reader.join(timeout=5)
        if process.returncode != 0:
            raise InstallError(
                f"Installing {self.engine} failed at: {' '.join(command[:3])} …\n"
                + "\n".join(lines)
            )


def _executable(env: Path, name: str) -> Path:
    return env / "Scripts" / f"{name}.exe" if os.name == "nt" else env / "bin" / name
