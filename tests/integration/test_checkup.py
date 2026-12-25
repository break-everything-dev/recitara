"""Is everything in place? The service looks, and asks nobody on the internet unasked."""

import pytest
from fastapi.testclient import TestClient
from studio_fakes import ToneEngine, toolbox

from recitara.contract.checkup import Condition, Finding, Part
from recitara.llm import ProviderInfo
from recitara.project.config import ConfigStore
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio

HOSTED = ProviderInfo(
    id="cloud", name="The Cloud", needs_key=False, default_model="big", base_url="https://a.example"
)
AT_HOME = HOSTED.model_copy(
    update={"id": "home", "name": "Home", "base_url": "http://localhost:1/v1"}
)


@pytest.fixture
def asked() -> list[str]:
    """Which language models were contacted."""
    return []


@pytest.fixture
def studio(tmp_path, asked: list[str]) -> Studio:
    def models(config) -> list[str]:
        asked.append(config.provider)
        return ["big"]

    return Studio(
        ProjectStore(tmp_path / "projects"),
        ConfigStore(tmp_path / "config.json", environ={}),
        toolbox(ToneEngine(), list_providers=lambda: [HOSTED, AT_HOME], list_models=models),
    )


def reader(findings: list[Finding]) -> Finding:
    return next(f for f in findings if f.part is Part.READER)


def test_every_part_is_looked_at_once(studio: Studio) -> None:
    assert [finding.part for finding in studio.checkup.examine()] == list(Part)


def test_a_model_on_the_internet_is_asked_only_if_somebody_wants_it(
    studio: Studio, asked: list[str]
) -> None:
    studio.services.update_config({"llm_provider": "cloud"})
    found = reader(studio.checkup.examine())
    assert (found.not_asked, asked) == ("a.example", [])
    found = reader(studio.checkup.examine(ask=True))
    assert (found.condition, found.not_asked, asked) == (Condition.OK, "", ["cloud"])
    assert found.detail == "The Cloud answers (a.example)"


def test_a_model_on_this_computer_is_asked_at_once(studio: Studio, asked: list[str]) -> None:
    studio.services.update_config({"llm_provider": "home", "llm_model": "small"})
    found = reader(studio.checkup.examine())
    assert asked == ["home"]
    assert found.condition is Condition.ADVICE
    assert "has no small" in found.detail


def test_the_service_tells_it_too(client: TestClient) -> None:
    findings = client.get("/api/checkup").json()
    assert [finding["part"] for finding in findings] == [part.value for part in Part]
    assert set(findings[0]) == {"part", "condition", "detail", "remedy", "not_asked"}
