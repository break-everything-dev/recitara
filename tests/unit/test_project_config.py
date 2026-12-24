"""Keys go in and never come out."""

import stat
import sys
from pathlib import Path

import pytest

from recitara.contract.services import Preferences
from recitara.ports import RecitaraError
from recitara.project.config import ConfigStore


@pytest.fixture
def config(tmp_path: Path) -> ConfigStore:
    return ConfigStore(tmp_path / "home" / "config.json", environ={})


def test_defaults_without_a_file(config: ConfigStore) -> None:
    loaded = config.load()
    assert (loaded.engine, loaded.llm_provider) == ("auto", "none")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
def test_the_file_is_private(config: ConfigStore, tmp_path: Path) -> None:
    config.update(keys={"cloud": "sk-1"})
    mode = (tmp_path / "home" / "config.json").stat().st_mode
    assert stat.S_IMODE(mode) == 0o600


def test_keys_are_stored_but_not_shown(config: ConfigStore) -> None:
    updated = config.update(Preferences(engine="tones"), {"cloud": " sk-secret "})
    assert config.key("cloud") == "sk-secret"
    assert config.known_keys(["cloud", "other"]) == {"cloud": "set", "other": ""}
    assert "sk-secret" not in f"{updated!r} {updated} {updated.model_dump()}"


def test_sending_back_what_was_shown_changes_nothing_and_empty_forgets(
    config: ConfigStore,
) -> None:
    config.update(keys={"cloud": "sk-1", "azure.region": "west"})
    config.update(keys=config.known_keys(["cloud", "other"]))
    assert config.key("cloud") == "sk-1"
    assert config.stored_keys_of("azure") == {"region": "west"}
    config.update(keys={"cloud": ""})
    assert config.known_keys(["cloud"]) == {"azure.region": "set", "cloud": ""}


def test_preferences_and_keys_do_not_overwrite_each_other(config: ConfigStore) -> None:
    config.update(Preferences(llm_model="big"))
    config.update(keys={"cloud": "sk-1"})
    config.update(Preferences(llm_model="small"))
    assert config.load().llm_model == "small"
    assert config.key("cloud") == "sk-1"


def test_where_a_key_comes_from(tmp_path: Path) -> None:
    environ = {"OPEN_AI_API_KEY": "general"}
    config = ConfigStore(tmp_path / "config.json", environ)
    assert config.key("open-ai") == "general"
    config.update(keys={"open-ai": "stored"})
    assert config.key("open-ai") == "stored"
    environ["RECITARA_OPEN_AI_API_KEY"] = "ours"
    assert config.key("open-ai") == "ours"
    environ["RECITARA_AZURE_REGION"] = "west"
    assert config.key("azure.region") == "west"


@pytest.mark.parametrize("name", ["../x", "", "A", "a b", "a.b.c"])
def test_odd_key_names_are_refused(config: ConfigStore, name: str) -> None:
    with pytest.raises(RecitaraError, match="not a name for a key"):
        config.update(keys={name: "x"})


def test_a_damaged_file_is_reported_without_quoting_it(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text('{"keys": {"cloud": "sk-secret"}, "engine": 3}')
    with pytest.raises(RecitaraError, match="is damaged") as caught:
        ConfigStore(file, environ={}).load()
    assert "sk-secret" not in str(caught.value)
    assert caught.value.__suppress_context__
