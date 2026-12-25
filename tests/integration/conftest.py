"""A studio with real files and fake features."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from http_helpers import TOKEN, finish
from served import Served, give_back, take_app
from studio_fakes import BOOK, ToneEngine, toolbox
from terminal import Run
from typer.testing import CliRunner

from key_vaults import Drawer
from recitara.cli.main import app as commands
from recitara.cli.session import Session
from recitara.client import Client, ServiceGoneError
from recitara.domain.engine import EngineTier
from recitara.project import ffmpeg
from recitara.project.config import ConfigStore
from recitara.project.jobs import JobRunner
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio

MakeStudio = Callable[..., Studio]

# No test may touch the credential store of whoever runs it, nor may a service that a test starts.
os.environ["RECITARA_KEY_STORE"] = "off"


@pytest.fixture(autouse=True)
def no_real_service(monkeypatch) -> None:
    """Keep a test from starting a process that would use, and download, the real engines."""

    def refuse(output: Path) -> None:
        raise AssertionError("this test would have started a real service")

    monkeypatch.setattr("recitara.client.starting._spawn", refuse)


@pytest.fixture
def make_studio(tmp_path: Path) -> Iterator[MakeStudio]:
    """Build studios that share one data folder, as after a restart."""
    made: list[Studio] = []
    vault = Drawer()

    def make(*engines: ToneEngine, **replaced: object) -> Studio:
        home = tmp_path / "home"
        studio = Studio(
            ProjectStore(home / "projects"),
            ConfigStore(home / "config.json", environ={}, find_vault=vault),
            toolbox(*engines, **replaced),
        )
        made.append(studio)
        return studio

    yield make
    for studio in made:
        studio.close()


@pytest.fixture
def book_file(tmp_path: Path) -> Path:
    path = tmp_path / "The_House.txt"
    path.write_text(BOOK, encoding="utf-8")
    return path


@pytest.fixture
def book(tmp_path: Path) -> dict:
    """What to send to have the test book read."""
    path = tmp_path / "books" / "The House.txt"
    path.parent.mkdir()
    path.write_text(BOOK, encoding="utf-8")
    return {"paths": [str(path)]}


@pytest.fixture
def make_client(make_studio, tmp_path: Path) -> Iterator:
    """Start services on the same data folder; closing one is stopping it."""
    open_clients: list[TestClient] = []

    def make(*engines: ToneEngine, tools: dict | None = None) -> TestClient:
        runner = JobRunner(tmp_path / "home" / "jobs.json")
        app = take_app(make_studio(*engines, **(tools or {})), runner)
        client = TestClient(
            app,
            base_url="http://localhost:8000",
            headers={"Authorization": f"Bearer {TOKEN}"},
            raise_server_exceptions=False,
        )
        client.__enter__()
        open_clients.append(client)
        return client

    yield make
    for client in open_clients:
        client.__exit__(None, None, None)
        give_back(client.app)


@pytest.fixture
def make_service(make_studio, tmp_path: Path) -> Iterator[Callable[..., Served]]:
    """Start real servers on the same data folder, one after the other."""
    running: list[Served] = []

    def make(*engines: ToneEngine, idle_s: float = 300, **replaced: object) -> Served:
        runner = JobRunner(tmp_path / "home" / "jobs.json", wait_s=10)
        served = Served(make_studio(*engines, **replaced), runner, idle_s=idle_s)
        running.append(served)
        return served

    yield make
    for served in running:
        served.stop()


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client(ToneEngine("tones"), ToneEngine("beeps", tier=EngineTier.REMOTE))


@pytest.fixture
def project(client: TestClient, book: dict) -> str:
    created = client.post("/api/projects", json=book)
    assert created.status_code == 201, created.text
    path = f"/api/projects/{created.json()['project']['id']}"
    assert finish(client, f"{path}/analyse", {"provider": "home"})["state"] == "succeeded"
    return path


@pytest.fixture
def rendered(client: TestClient, project: str) -> str:
    assert finish(client, f"{project}/render")["state"] == "succeeded"
    return project


# --- The command line ----------------------------------------------------------------------


@pytest.fixture
def make_run(make_studio, make_service, tmp_path: Path, monkeypatch) -> Callable[..., Run]:
    """Run commands next to a service on the same data folder, started when first needed."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr(ffmpeg, "missing", lambda: "")

    def make(*engines: ToneEngine, **replaced: object) -> Run:
        served: list[Served] = []

        def reach(start: bool) -> Client:
            if served and served[-1].ended(0):
                served.pop()
            if not served:
                if not start:
                    raise ServiceGoneError("The background service is not running.")
                served.append(make_service(*engines, **replaced))
            return Client(served[-1].line())

        def run(*args: object, stdin: str | None = None) -> Any:
            session = Session(lambda: make_studio(*engines, **replaced), reach)
            return CliRunner().invoke(commands, [str(a) for a in args], obj=session, input=stdin)

        return run

    return make


@pytest.fixture
def run(make_run) -> Run:
    return make_run(ToneEngine("tones"), ToneEngine("beeps"))
