"""Keys go in and never come out, and not into a readable file unless their owner agrees."""

import stat
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from key_vaults import Drawer
from recitara.contract.errors import NoKeyStoreError
from recitara.contract.services import Preferences
from recitara.ports import RecitaraError
from recitara.project import vault
from recitara.project.config import ConfigStore
from recitara.project.vault import KeyStoreError, SystemVault, system_vault


@pytest.fixture
def drawer() -> Drawer:
    return Drawer()


@pytest.fixture
def config(tmp_path: Path, drawer: Drawer) -> ConfigStore:
    return ConfigStore(tmp_path / "home" / "config.json", environ={}, find_vault=drawer)


def without_store(tmp_path: Path) -> ConfigStore:
    return ConfigStore(tmp_path / "home" / "config.json", environ={}, find_vault=lambda _: None)


def written(tmp_path: Path) -> str:
    return (tmp_path / "home" / "config.json").read_text(encoding="utf-8")


def test_defaults_without_a_file(config: ConfigStore) -> None:
    loaded = config.load()
    assert (loaded.engine, loaded.llm_provider) == ("auto", "none")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
def test_the_file_is_private(tmp_path: Path) -> None:
    without_store(tmp_path).update(keys={"cloud": "sk-1"}, keys_in_file=True)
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
    config = ConfigStore(tmp_path / "config.json", environ, find_vault=Drawer())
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


# --- Where they are kept ---------------------------------------------------------------------


def test_a_key_goes_to_the_credential_store_and_never_into_the_file(
    config: ConfigStore, drawer: Drawer, tmp_path: Path
) -> None:
    config.update(keys={"cloud": "sk-secret"})
    assert drawer.secrets == {"cloud": "sk-secret"}
    assert "sk-secret" not in written(tmp_path)
    assert "cloud" in written(tmp_path)
    config.update(keys={"cloud": ""})
    assert drawer.secrets == {}
    assert config.key("cloud") == ""


def test_without_a_credential_store_the_owner_decides(tmp_path: Path) -> None:
    config = without_store(tmp_path)
    with pytest.raises(NoKeyStoreError, match="environment variable"):
        config.update(keys={"cloud": "sk-secret"})
    assert config.known_keys(["cloud"]) == {"cloud": ""}
    config.update(keys={"cloud": "sk-secret"}, keys_in_file=True)
    assert config.key("cloud") == "sk-secret"
    # Forgetting one, and changing anything else, needs no agreement.
    config.update(Preferences(llm_model="big"))
    config.update(keys={"cloud": ""})
    assert "sk-secret" not in written(tmp_path)


def test_keys_in_the_file_move_as_soon_as_there_is_a_better_place(
    config: ConfigStore, drawer: Drawer, tmp_path: Path
) -> None:
    file = tmp_path / "home" / "config.json"
    file.parent.mkdir()
    file.write_text('{"engine": "tones", "keys": {"cloud": "sk-1", "azure.region": "west"}}')
    assert config.key("cloud") == "sk-1"
    assert config.move_keys() == ("azure.region", "cloud")
    assert config.move_keys() == ()
    assert drawer.secrets == {"cloud": "sk-1", "azure.region": "west"}
    assert "sk-1" not in written(tmp_path)
    assert config.load().engine == "tones"
    assert config.key("cloud") == "sk-1"


def test_a_key_that_cannot_be_moved_is_not_lost(
    config: ConfigStore, drawer: Drawer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    without_store(tmp_path).update(keys={"cloud": "sk-1"}, keys_in_file=True)

    def locked(key: str, secret: str) -> None:
        raise KeyStoreError("The drawer is locked.")

    monkeypatch.setattr(drawer, "put", locked)
    with pytest.raises(KeyStoreError):
        config.move_keys()
    assert config.key("cloud") == "sk-1"


def test_a_store_that_does_not_answer_keeps_nobody_else_waiting(
    config: ConfigStore, drawer: Drawer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    without_store(tmp_path).update(keys={"cloud": "sk-1"}, keys_in_file=True)
    other = without_store(tmp_path)

    def owner_is_away() -> None:
        # Meanwhile somebody else changes something, and takes the key back.
        other.update(Preferences(engine="tones"))
        other.update(keys={"cloud": ""})

    monkeypatch.setattr(drawer, "wake", owner_is_away)
    assert config.move_keys() == ()
    assert (config.load().engine, config.key("cloud"), drawer.secrets) == ("tones", "", {})


def test_a_locked_store_can_be_done_without_if_the_owner_agrees(
    config: ConfigStore, drawer: Drawer
) -> None:
    drawer.locked = True
    with pytest.raises(KeyStoreError, match="locked"):
        config.update(keys={"cloud": "sk-1"})
    config.update(keys={"cloud": "sk-1"}, keys_in_file=True)
    assert (config.key("cloud"), config.keys_to_move()) == ("sk-1", ("cloud",))
    config.update(keys={"cloud": ""})  # It has nothing to do with the store.
    config.update(keys={"cloud": "sk-2"}, keys_in_file=True)
    drawer.locked = False
    config.move_keys()
    assert (config.keys_to_move(), drawer.secrets) == ((), {"cloud": "sk-2"})


def test_a_key_out_of_reach_is_not_said_to_be_deleted(
    config: ConfigStore, drawer: Drawer, tmp_path: Path
) -> None:
    config.update(keys={"cloud": "sk-1"})
    with pytest.raises(KeyStoreError, match="it was not deleted"):
        without_store(tmp_path).update(keys={"cloud": ""})
    assert config.load().keys_in_store == ("cloud",)
    config.update(keys={"cloud": ""})
    assert drawer.secrets == {}


def test_the_store_is_asked_once_and_only_for_the_key_itself(
    config: ConfigStore, drawer: Drawer
) -> None:
    config.update(keys={"cloud": "sk-1"})
    assert config.known_keys(["cloud"]) == {"cloud": "set"}
    assert drawer.asked == []
    assert [config.key("cloud"), config.key("cloud")] == ["sk-1", "sk-1"]
    assert drawer.asked == ["cloud"]


def test_a_key_that_another_process_replaced_is_read_again(
    config: ConfigStore, drawer: Drawer, tmp_path: Path
) -> None:
    config.update(keys={"cloud": "sk-1"})
    before = config.version()
    assert config.key("cloud") == "sk-1"
    other = ConfigStore(tmp_path / "home" / "config.json", environ={}, find_vault=drawer)
    other.update(keys={"cloud": "sk-2"})
    assert config.version() != before
    assert config.key("cloud") == "sk-2"


def test_a_key_out_of_reach_says_what_to_do(config: ConfigStore, tmp_path: Path) -> None:
    config.update(keys={"cloud": "sk-1"})
    with pytest.raises(KeyStoreError, match="RECITARA_CLOUD_API_KEY"):
        without_store(tmp_path).key("cloud")


# --- The system's own ------------------------------------------------------------------------


class Backend:
    """What the library offers for one system."""

    priority = 5

    def __init__(self) -> None:
        self.kept: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, key: str) -> str | None:
        return self.kept.get((service, key))

    def set_password(self, service: str, key: str, secret: str) -> None:
        self.kept[service, key] = secret

    def delete_password(self, service: str, key: str) -> None:
        from keyring.errors import PasswordDeleteError

        if self.kept.pop((service, key), None) is None:
            raise PasswordDeleteError(key)


def test_the_systems_store_keeps_returns_and_forgets() -> None:
    backend = Backend()
    store = SystemVault(backend, "the keyring", "Recitara")
    store.put("cloud", "sk-1")
    assert backend.kept == {("Recitara", "cloud"): "sk-1"}
    assert store.get("cloud") == "sk-1"
    store.drop("cloud")
    store.drop("cloud")
    assert store.get("cloud") == ""


def test_a_store_that_never_answers_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    released = threading.Event()
    backend = Backend()
    monkeypatch.setattr(backend, "get_password", lambda *_: released.wait(10))
    monkeypatch.setattr(vault, "_PATIENCE_S", 0.05)
    with pytest.raises(KeyStoreError, match="may be locked"):
        SystemVault(backend, "the keyring", "Recitara").get("cloud")
    released.set()


def test_a_refusal_never_quotes_the_secret(caplog: pytest.LogCaptureFixture) -> None:
    class Talkative(Backend):
        def set_password(self, service: str, key: str, secret: str) -> None:
            raise ValueError(f"cannot store {secret}")

    with pytest.raises(KeyStoreError) as caught:
        SystemVault(Talkative(), "the keyring", "Recitara").put("cloud", "sk-secret")
    assert "sk-secret" not in f"{caught.value} {caplog.text}"


def test_it_can_be_switched_off(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(sys.modules, "fake_backend", SimpleNamespace(Keyring=Backend))
    monkeypatch.setitem(vault._STORES, sys.platform, ("fake_backend", "Keyring", "the keyring"))
    monkeypatch.setenv("RECITARA_KEY_STORE", "off")
    assert system_vault(tmp_path) is None
    monkeypatch.delenv("RECITARA_KEY_STORE")
    found = system_vault(tmp_path)
    assert found is not None
    assert found.name == "the keyring"
    monkeypatch.setattr(Backend, "priority", 0)
    assert system_vault(tmp_path) is None
