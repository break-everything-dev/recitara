"""A studio with real files and fake features."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from http_helpers import TOKEN, finish
from served import Served
from studio_fakes import BOOK, ToneEngine, toolbox

from recitara.domain.engine import EngineTier
from recitara.project.config import ConfigStore
from recitara.project.jobs import JobRunner
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio
from recitara.service.app import create_app

MakeStudio = Callable[..., Studio]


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

    def make(*engines: ToneEngine, **replaced: object) -> Studio:
        home = tmp_path / "home"
        studio = Studio(
            ProjectStore(home / "projects"),
            ConfigStore(home / "config.json", environ={}),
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
        app = create_app(make_studio(*engines, **(tools or {})), runner, token=TOKEN)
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
