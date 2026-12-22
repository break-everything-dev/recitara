"""A studio with real files and fake features."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from http_helpers import UPLOAD, finish
from studio_fakes import BOOK, ToneEngine, toolbox

from recitara.domain.engine import EngineTier
from recitara.project.config import ConfigStore
from recitara.project.jobs import JobRunner
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio
from recitara.server.app import create_app

MakeStudio = Callable[..., Studio]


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
def make_client(make_studio, tmp_path: Path) -> Iterator:
    """Start servers on the same data folder; closing one is stopping it."""
    open_clients: list[TestClient] = []

    def make(*engines: ToneEngine, host: str = "localhost:8000", **options) -> TestClient:
        tools = options.pop("tools", {})
        app = create_app(
            make_studio(*engines, **tools), JobRunner(tmp_path / "home" / "jobs.json"), **options
        )
        client = TestClient(app, base_url=f"http://{host}", raise_server_exceptions=False)
        client.__enter__()
        open_clients.append(client)
        return client

    yield make
    for client in open_clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client(ToneEngine("tones"), ToneEngine("beeps", tier=EngineTier.REMOTE))


@pytest.fixture
def project(client: TestClient) -> str:
    created = client.post("/api/projects", files=UPLOAD)
    assert created.status_code == 201, created.text
    path = f"/api/projects/{created.json()['id']}"
    assert finish(client, f"{path}/analyse", {"provider": "home"})["state"] == "succeeded"
    return path


@pytest.fixture
def rendered(client: TestClient, project: str) -> str:
    assert finish(client, f"{project}/render")["state"] == "succeeded"
    return project
