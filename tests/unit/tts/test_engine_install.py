"""Creating and removing private environments, with a stand-in for uv."""

import os
import sys
from pathlib import Path

import pytest

from recitara.ports import CancelledByUserError
from recitara.tts.worker.environment import InstallError, PrivateEnvironment

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the stand-in is a shell script")

UV = """#!/bin/sh
echo "$@" >> "{log}"
if [ "$1" = venv ]; then for last; do :; done; mkdir -p "$last/bin"; fi
if [ "$1" = pip ]; then {on_install}; fi
"""


@pytest.fixture
def log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    fake_uv(tmp_path, "echo Installed 40 packages")
    return tmp_path / "log"


def fake_uv(folder: Path, on_install: str) -> None:
    uv = folder / "uv"
    uv.write_text(UV.format(log=folder / "log", on_install=on_install))
    uv.chmod(0o755)


class Watcher:
    def __init__(self, stop_at: str = "never") -> None:
        self.messages: list[str] = []
        self.stop_at = stop_at

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        self.messages.append(message)
        if self.stop_at in message:
            raise CancelledByUserError("stopped")


def test_installs_once_and_again_when_the_requirements_change(log: Path) -> None:
    environment = PrivateEnvironment("toy", ("toy==1",))
    environment.create(Watcher())
    environment.create(Watcher())
    assert environment.ready
    assert log.read_text().count("pip install") == 1
    assert "toy==1" in log.read_text()

    newer = PrivateEnvironment("toy", ("toy==2",))
    assert not newer.ready
    newer.create(Watcher())
    assert newer.ready
    assert not environment.ready


def test_a_failed_install_leaves_nothing_behind_and_quotes_the_reason(log: Path) -> None:
    fake_uv(log.parent, "echo 'No space left on device'; exit 1")
    environment = PrivateEnvironment("toy", ("toy==1",))
    with pytest.raises(InstallError, match="No space left on device"):
        environment.create(Watcher())
    assert not (environment.folder / "env").exists()


def test_cancelling_stops_the_installer_and_cleans_up(log: Path) -> None:
    fake_uv(log.parent, "echo Downloading; sleep 30")
    environment = PrivateEnvironment("toy", ("toy==1",))
    with pytest.raises(CancelledByUserError):
        environment.create(Watcher(stop_at="Downloading"))
    assert not (environment.folder / "env").exists()


def test_removal_deletes_packages_and_weights(log: Path) -> None:
    environment = PrivateEnvironment("toy", ("toy==1",))
    environment.create(Watcher())
    environment.models.mkdir()
    environment.delete()
    assert not environment.folder.exists()
    environment.delete()


def test_the_engine_does_not_inherit_our_python_settings(
    log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(Path(sys.executable).parent))
    variables = PrivateEnvironment("toy", ()).variables()
    assert "PYTHONPATH" not in variables
    assert variables["HF_HOME"].endswith("toy/models")


def test_only_an_engine_that_is_being_installed_may_use_the_internet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    environment = PrivateEnvironment("toy", ())
    assert environment.variables()["HF_HUB_OFFLINE"] == "1"
    assert "HF_HUB_OFFLINE" not in environment.variables(fetching=True)
