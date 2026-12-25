"""Creating and removing private environments, with a stand-in for uv."""

import hashlib
import os
import sys
import tomllib
from pathlib import Path

import pytest

from recitara.ports import CancelledByUserError
from recitara.tts import worker
from recitara.tts.chatterbox import ChatterboxEngine
from recitara.tts.pocket import PocketEngine
from recitara.tts.qwen3 import Qwen3Engine
from recitara.tts.worker.cards import suitable_build
from recitara.tts.worker.engine import IsolatedEngine
from recitara.tts.worker.environment import _OLDEST_UV, InstallError, PrivateEnvironment

LISTS = Path(worker.__file__).with_name("lists")

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the stand-in is a shell script")

UV = """#!/bin/sh
if [ "$1" = --version ]; then echo "uv {version} (some build)"; exit; fi
echo "$@" >> "{log}"
echo "cache $UV_CACHE_DIR" >> "{log}"
mkdir -p "$UV_CACHE_DIR" "$UV_PROJECT_ENVIRONMENT/bin"
{on_install}
"""


@pytest.fixture
def log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setattr("recitara.tts.worker.environment._LISTS", tmp_path / "lists")
    write_list(tmp_path, "toy==1")
    fake_uv(tmp_path, "echo Installed 40 packages")
    return tmp_path / "log"


def write_list(folder: Path, content: str) -> None:
    toy = folder / "lists" / "toy"
    toy.mkdir(parents=True, exist_ok=True)
    (toy / "pyproject.toml").write_text("[project]")
    (toy / "uv.lock").write_text(content)


def fake_uv(folder: Path, on_install: str, version: str = "0.8.0") -> None:
    uv = folder / "uv"
    uv.write_text(UV.format(log=folder / "log", on_install=on_install, version=version))
    uv.chmod(0o755)


class Watcher:
    def __init__(self, stop_at: str = "never") -> None:
        self.messages: list[str] = []
        self.stop_at = stop_at

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        self.messages.append(message)
        if self.stop_at in message:
            raise CancelledByUserError("stopped")


def test_installs_what_is_on_the_list_once_and_again_when_that_changes(log: Path) -> None:
    environment = PrivateEnvironment("toy")
    environment.create(Watcher())
    environment.create(Watcher())
    assert environment.ready
    said = log.read_text()
    assert said.count("sync") == 1
    assert "--frozen" in said
    assert "--extra cpu" in said
    assert (environment.folder / "uv.lock").read_text() == "toy==1"

    write_list(log.parent, "toy==2")
    assert not environment.ready
    environment.create(Watcher())
    assert environment.ready


@pytest.mark.parametrize("version", ["0.7.22", "0.4.30", "unknown"])
def test_an_installer_that_is_too_old_is_not_used(
    log: Path, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    fake_uv(log.parent, "echo Installed 40 packages", version)
    commands: list[list[str]] = []
    monkeypatch.setattr(PrivateEnvironment, "_run", lambda _, command, __: commands.append(command))
    environment = PrivateEnvironment("toy")
    (environment.folder / "env").mkdir(parents=True)
    monkeypatch.setattr("shutil.rmtree", lambda *_, **__: None)
    environment.create(Watcher())
    own = environment.folder / "uv"
    assert commands[0] == [sys.executable, "-m", "venv", str(own)]
    assert "--require-hashes" in commands[1]
    assert commands[2][0].startswith(str(own))


def test_the_lists_ask_for_the_installer_that_we_take() -> None:
    oldest = ">=" + ".".join(str(part) for part in _OLDEST_UV)
    for engine in ("chatterbox", "pocket", "qwen3"):
        wanted = tomllib.loads((LISTS / engine / "pyproject.toml").read_text(encoding="utf-8"))
        assert wanted["tool"]["uv"]["required-version"] == oldest


def test_what_the_installer_keeps_for_itself_goes_when_it_is_done(log: Path) -> None:
    environment = PrivateEnvironment("toy")
    environment.create(Watcher())
    cache = environment.folder / "cache"
    assert f"cache {cache}" in log.read_text()
    assert not cache.exists()


def test_an_environment_from_before_there_were_lists_is_still_good(log: Path) -> None:
    environment = PrivateEnvironment("toy", before=("toy==0", "part<2"))
    marker = environment.folder / "env" / "recitara-installed"
    marker.parent.mkdir(parents=True)
    marker.write_text(hashlib.sha256(b"toy==0\npart<2").hexdigest())
    assert environment.ready
    environment.create(Watcher())
    assert not log.exists()


def test_a_failed_install_leaves_nothing_behind_and_quotes_the_reason(log: Path) -> None:
    fake_uv(log.parent, "echo 'No space left on device'; exit 1")
    environment = PrivateEnvironment("toy")
    with pytest.raises(InstallError, match="No space left on device"):
        environment.create(Watcher())
    assert not (environment.folder / "env").exists()


def test_cancelling_stops_the_installer_and_cleans_up(log: Path) -> None:
    fake_uv(log.parent, "echo Downloading; sleep 30")
    environment = PrivateEnvironment("toy")
    with pytest.raises(CancelledByUserError):
        environment.create(Watcher(stop_at="Downloading"))
    assert not (environment.folder / "env").exists()


def test_removal_deletes_packages_and_weights(log: Path) -> None:
    environment = PrivateEnvironment("toy")
    environment.create(Watcher())
    environment.models.mkdir()
    environment.delete()
    assert not environment.folder.exists()
    environment.delete()


def test_the_engine_does_not_inherit_our_python_settings(
    log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(Path(sys.executable).parent))
    variables = PrivateEnvironment("toy").variables()
    assert "PYTHONPATH" not in variables
    assert variables["HF_HOME"].endswith("toy/models")


def test_only_an_engine_that_is_being_installed_may_use_the_internet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    environment = PrivateEnvironment("toy")
    assert environment.variables()["HF_HUB_OFFLINE"] == "1"
    assert "HF_HUB_OFFLINE" not in environment.variables(fetching=True)


# --- The lists and the builds ------------------------------------------------------------------


@pytest.mark.parametrize("engine", [ChatterboxEngine, PocketEngine, Qwen3Engine])
def test_every_package_an_engine_gets_is_known_by_its_digest(engine: type[IsolatedEngine]) -> None:
    environment = engine.environment
    listed = tomllib.loads((LISTS / environment.engine / "uv.lock").read_text(encoding="utf-8"))
    outside = [package for package in listed["package"] if "registry" in package["source"]]
    assert len(outside) > 50
    for package in outside:
        files = [*package.get("wheels", []), *filter(None, [package.get("sdist")])]
        assert files, package["name"]
        assert all(file["hash"].startswith("sha256:") for file in files), package["name"]
    asked = tomllib.loads((LISTS / environment.engine / "pyproject.toml").read_text("utf-8"))
    builds = set(asked["project"]["optional-dependencies"])
    assert builds == {"cpu", *environment.builds}


def test_the_installer_itself_has_a_version_and_digests() -> None:
    lines = (LISTS / "uv.txt").read_text(encoding="utf-8").splitlines()
    wanted = [line for line in lines if line and not line.lstrip().startswith(("#", "--hash"))]
    assert len(wanted) == 1
    assert wanted[0].startswith("uv==")
    assert sum("--hash=sha256:" in line for line in lines) > 10


@pytest.mark.parametrize(
    ("answer", "offered", "build"),
    [
        ("590.48.01, 8.9", ("cu130", "cu126"), "cu130"),
        ("560.35.03, 8.6", ("cu130", "cu126"), "cu126"),
        ("590.48.01, 6.1", ("cu130", "cu126"), "cu126"),  # Too old for the newer build.
        ("590.48.01, 12.0", ("cu130", "cu126"), "cu130"),
        ("572.16, 12.0", ("cu130", "cu126"), "cpu"),  # Too new for the older one.
        ("590.48.01, 12.0", ("cu124",), "cpu"),
        ("590.48.01, 8.9", ("cu124",), "cu124"),
        ("470.82.01, 7.5", ("cu130", "cu126"), "cpu"),
        ("NVIDIA-SMI has failed", ("cu130", "cu126"), "cpu"),
    ],
)
def test_the_build_fits_the_card(
    log: Path, answer: str, offered: tuple[str, ...], build: str
) -> None:
    assert suitable_build(offered) == "cpu"
    program = log.parent / "nvidia-smi"
    program.write_text(f'#!/bin/sh\necho "{answer}"\n')
    program.chmod(0o755)
    assert suitable_build(offered) == build
