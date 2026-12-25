"""Whom Recitara may contact, and that nobody is contacted against somebody's wish."""

import json
import re
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

import recitara
from recitara import internet
from recitara.contract.keys import from_header, keys_in, to_header
from recitara.contract.services import Preferences
from recitara.fetch import fetch
from recitara.ingest import catalogue, gutenberg
from recitara.internet import OfflineError, Wish
from recitara.llm.http import Service
from recitara.llm.providers import PROVIDERS
from recitara.project.config import ConfigStore
from recitara.soundscape.catalogue import load_catalogue
from recitara.surroundings import lending
from recitara.tts import elevenlabs, gemini, kokoro, openai, piper, references, web
from recitara.tts.registry import list_engines
from recitara.tts.worker import engine, environment
from recitara.validation import model_files

SOURCE = Path(recitara.__file__).parent


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    monkeypatch.delenv("RECITARA_OFFLINE", raising=False)
    return tmp_path


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RECITARA_OFFLINE", "1")


def test_by_default_the_internet_may_be_used() -> None:
    assert not Preferences().offline
    assert internet.offline_by() is Wish.NOBODY
    internet.allow("https://huggingface.co/x", "download x")


def test_the_setting_counts_as_soon_as_it_is_saved(home: Path) -> None:
    ConfigStore(home / "config.json", environ={}).update(Preferences(offline=True))
    assert internet.offline_by() is Wish.SETTING
    with pytest.raises(OfflineError) as refusal:
        internet.allow("https://huggingface.co/x", "download x", instead="Whistle.")
    told = str(refusal.value)
    assert told.startswith(
        "Recitara is set to stay offline, so it did not download x (huggingface.co). Whistle. "
    )
    assert "recitara config set offline off" in told


@pytest.mark.parametrize(
    ("said", "wish"), [("1", Wish.VARIABLE), ("yes", Wish.VARIABLE), ("0", Wish.NOBODY)]
)
def test_the_environment_variable_beats_the_setting(
    home: Path, monkeypatch: pytest.MonkeyPatch, said: str, wish: Wish
) -> None:
    ConfigStore(home / "config.json", environ={}).update(Preferences(offline=True))
    monkeypatch.setenv("RECITARA_OFFLINE", said)
    assert internet.offline_by() is wish
    if wish:
        with pytest.raises(OfflineError, match="remove RECITARA_OFFLINE from the environment"):
            internet.allow("https://huggingface.co/x", "download x")


def test_a_command_takes_its_wish_along_to_the_service() -> None:
    sent = to_header(keys_in({"RECITARA_OFFLINE": "1", "HOME": "/somewhere"}))
    with lending(from_header(sent)):
        assert internet.is_offline()
    assert not internet.is_offline()


def test_a_damaged_configuration_is_no_permission(home: Path) -> None:
    (home / "config.json").write_text("{offline")
    with pytest.raises(OfflineError, match="is damaged"):
        internet.allow("https://huggingface.co/x", "download x")


@pytest.mark.usefixtures("offline")
@pytest.mark.parametrize(
    ("address", "here"),
    [
        ("http://localhost:11434", True),
        ("http://127.0.0.1:8880/v1", True),
        ("http://[::1]:1234/v1", True),
        ("http://0.0.0.0:11434", True),
        ("http://192.168.0.7:11434", False),
        ("http://localhost.example.org", False),
        ("https://api.openai.com/v1", False),
        ("nonsense", False),
    ],
)
def test_only_this_computer_can_be_asked_offline(address: str, here: bool) -> None:
    assert internet.is_here(address) is here
    if here:
        internet.allow(address, "ask it")
    else:
        with pytest.raises(OfflineError):
            internet.allow(address, "ask it")


@pytest.mark.usefixtures("offline")
@pytest.mark.parametrize(
    "ask",
    [
        lambda folder: fetch("https://huggingface.co/a.bin", folder / "a.bin"),
        lambda folder: gutenberg.download(14522, folder),
        lambda _: gutenberg.search("canterville ghost"),
        lambda _: web.send("ElevenLabs", "GET", "https://api.elevenlabs.io/v2/voices", headers={}),
        lambda _: Service("OpenAI", "https://api.openai.com/v1").get("/models"),
        lambda _: references.reference_clip("p239"),
        lambda _: environment.PrivateEnvironment("toy").create(internet),  # type: ignore[arg-type]
    ],
)
def test_nothing_is_even_tried_offline(
    ask: Callable[[Path], object], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("a request went out")

    monkeypatch.setattr(httpx.Client, "send", refuse)
    with pytest.raises(OfflineError, match="stay offline, so it did not "):
        ask(tmp_path)


def test_every_address_that_recitara_uses_is_on_the_list() -> None:
    files = (*kokoro.KokoroEngine.files, *piper.PiperEngine.files)
    providers = (p.info.base_url for p in PROVIDERS.values())
    used = [
        *(file.url for file in files),
        *(recording.url for recording in load_catalogue()),
        *(address for address in providers if address and not internet.is_here(address)),
        *(catalogue.SITE, elevenlabs._API, gemini._URL, openai._URL, references._HOST),
        *(engine._WEIGHTS, environment._PACKAGES, model_files._HUB),
        *(f"https://{host}" for info in list_engines() for host in info.hosts),
    ]
    assert [address for address in used if internet.known_host(address) is None] == []


def test_the_readme_lists_everybody_with_reason_and_occasion() -> None:
    page = (SOURCE.parents[1] / "README.md").read_text(encoding="utf-8")
    section = page.split("## Recitara and the internet")[1].split("\n## ")[0]
    rows = [line.strip("| ").split(" | ") for line in section.splitlines() if line.startswith("|")]
    told = [(names.replace("`", ""), purpose, trigger) for names, purpose, trigger in rows[2:]]
    gets_text = ". **It gets the text of the book**"
    assert told == [
        (host.names, f"{host.purpose}{gets_text if host.gets_text else ''}", host.trigger)
        for host in internet.HOSTS
    ]


def test_the_packages_of_the_large_engines_come_from_nobody_else() -> None:
    lists = list((SOURCE / "tts" / "worker" / "lists").glob("*/uv.lock"))
    assert lists
    for file in lists:
        for address in set(re.findall(r'https?://[^/"]+', file.read_text(encoding="utf-8"))):
            assert internet.known_host(address), f"{address} in {file.parent.name}"


def test_an_engine_names_everybody_its_files_come_from() -> None:
    for kind in (kokoro.KokoroEngine, piper.PiperEngine):
        assert {internet.host_of(file.url) for file in kind.files} == set(kind.info.hosts)


def test_whoever_can_send_requests_asks_first() -> None:
    """A new way out must go through ``internet``, and be listed there and here."""
    sends = re.compile(
        r"httpx\.(get|post|request|stream|Client)\(|snapshot_download\(|download_model\("
    )
    asks = re.compile(r"\ballow\(")
    ways_out = {
        str(file.relative_to(SOURCE)): bool(asks.search(text))
        for file in SOURCE.rglob("*.py")
        if sends.search(text := file.read_text(encoding="utf-8"))
        # Our own service, and scripts that run where Recitara does not exist.
        and not file.is_relative_to(SOURCE / "client")
        and file.parent.name != "guests"
    }
    assert ways_out == {
        str(Path("fetch.py")): True,
        str(Path("llm/http.py")): True,
        str(Path("tts/web.py")): True,
        str(Path("validation/model_files.py")): True,
    }


def test_the_libraries_that_come_along_are_told_to_report_nothing() -> None:
    import os

    for variable in ("ORT_DISABLE_TELEMETRY", "HF_HUB_DISABLE_TELEMETRY", "DO_NOT_TRACK"):
        assert os.environ[variable] == "1"


def test_old_settings_still_load(home: Path) -> None:
    (home / "config.json").write_text(json.dumps({"engine": "piper", "keys": {}}))
    assert ConfigStore(home / "config.json", environ={}).load().offline is False
    assert not internet.is_offline()
