"""Private Python environments for engines that would quarrel with ours over versions."""

import hashlib
import os
import re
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
from recitara.tts.worker.cards import suitable_build

_PYTHON = "3.12"
"""All engines offer wheels for it. The installer fetches it if it is not there."""
_LISTS = Path(__file__).with_name("lists")
_LIST_FILES = ("pyproject.toml", "uv.lock")
_ONLY_FOR_INSTALLING = ("cache", "uv")
_PACKAGES = "https://pypi.org"
_OLDEST_UV = (0, 8)
"""An older installer refuses our lists, which say so themselves."""


class InstallError(RecitaraError):
    """An engine could not be installed."""


def _version_of(uv: str) -> tuple[int, ...]:
    """Return the version of an installer, or ``()`` if it does not say."""
    try:
        said = subprocess.run([uv, "--version"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ()
    found = re.match(r"uv (\d+)\.(\d+)", said.stdout)
    return (int(found[1]), int(found[2])) if found else ()


@dataclass(frozen=True, slots=True)
class PrivateEnvironment:
    """One folder per engine: ``env`` holds the packages, ``models`` the weights.

    What is installed is written down in ``lists/<engine>``: every package, with its version and
    digest, as it was when we tested the engine. A package that somebody publishes tomorrow
    reaches nobody through us.
    """

    engine: str
    builds: tuple[str, ...] = ()
    """Builds of PyTorch for NVIDIA cards that the list knows, best first, e.g. ``cu130``."""
    before: tuple[str, ...] = ()
    """What was asked for before there were lists. Such an environment still does."""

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
        """True once everything on the list has been installed completely."""
        if not self._marker.exists():
            return False
        earlier = hashlib.sha256("\n".join(self.before).encode()).hexdigest()
        return self._marker.read_text(encoding="utf-8") in {self._fingerprint, earlier}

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
            for file in _LIST_FILES:
                shutil.copyfile(self._list / file, self.folder / file)
            build = suitable_build(self.builds)
            wanted = ["--frozen", "--no-dev", "--extra", build, "--python", _PYTHON]
            self._run(
                [self._uv(progress), "sync", "--project", str(self.folder), *wanted], progress
            )
        except BaseException:
            shutil.rmtree(env, ignore_errors=True)  # half an environment only confuses
            raise
        finally:
            for leftover in _ONLY_FOR_INSTALLING:
                shutil.rmtree(self.folder / leftover, ignore_errors=True)
        self._marker.write_text(self._fingerprint, encoding="utf-8")

    def _uv(self, progress: Progress) -> str:
        """Return the installer: the one that is there, or one in a corner of its own."""
        if (uv := shutil.which("uv")) and _version_of(uv) >= _OLDEST_UV:
            return uv
        corner = self.folder / "uv"
        self._run([sys.executable, "-m", "venv", str(corner)], progress)
        listed = ["--require-hashes", "--only-binary", ":all:", "-r", str(_LISTS / "uv.txt")]
        pip = [str(_executable(corner, "python")), "-m", "pip", "install"]
        self._run([*pip, *listed], progress)
        return str(_executable(corner, "uv"))

    def delete(self) -> None:
        """Remove packages and weights."""
        if self.folder.exists():
            shutil.rmtree(self.folder)

    @property
    def _marker(self) -> Path:
        return self.folder / "env" / "recitara-installed"

    @property
    def _fingerprint(self) -> str:
        return hashlib.sha256((self._list / "uv.lock").read_bytes()).hexdigest()

    @property
    def _list(self) -> Path:
        return _LISTS / self.engine

    def _places(self) -> dict[str, str]:
        """Keep the installer to this folder, so that deleting it leaves nothing elsewhere.

        Packages that stay in its cache afterwards can be several gigabytes.
        """
        return {
            "UV_NO_PROGRESS": "1",
            "UV_PROJECT_ENVIRONMENT": str(self.folder / "env"),
            "UV_CACHE_DIR": str(self.folder / "cache"),
            "UV_PYTHON_INSTALL_DIR": str(self.folder / "python"),
            "PIP_NO_CACHE_DIR": "1",
        }

    def _run(self, command: Sequence[str], progress: Progress) -> None:
        """Run an installation step, passing on what it says and stopping if asked to."""
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**self.variables(fetching=True), **self._places()},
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
