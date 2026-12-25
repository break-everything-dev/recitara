from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import pytest

from recitara.domain.engine import EngineTier
from recitara.domain.voice import EngineVoice
from recitara.ports import EngineUnavailableError, SpeechEngine, SpeechRequest
from recitara.tts import registry
from recitara.tts.credentials import set_credentials


@pytest.fixture(autouse=True)
def _nothing_installed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """A computer with no programs on the PATH and an empty Recitara folder."""
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr("recitara.tts.memory.ctypes.CDLL", Mock())  # the real system's library
    registry._all.cache_clear()
    yield
    registry._all.cache_clear()


def test_every_engine_keeps_the_promises_of_the_port() -> None:
    infos = registry.list_engines()
    assert len({info.id for info in infos}) == len(infos)
    for info in infos:
        engine = registry.get_engine(info.id)
        assert isinstance(engine, SpeechEngine)
        assert info.licence
        assert info.summary
        assert info.recommended_for
        status = engine.status()
        assert status.available or (status.reason and status.fix)
        engine.close()


def test_the_default_recommendation_comes_first_and_the_robot_last() -> None:
    ids = [info.id for info in registry.list_engines()]
    assert ids[0] == "kokoro"
    assert ids[-1] == "espeak"


@pytest.fixture
def no_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the packages of the engines that only need files besides."""
    monkeypatch.setattr("recitara.tts.downloads.find_spec", lambda _: None)


@pytest.mark.usefixtures("no_packages")
def test_auto_explains_what_to_run_when_nothing_is_installed() -> None:
    with pytest.raises(EngineUnavailableError, match="recitara engines install kokoro"):
        registry.get_engine("auto")


@pytest.mark.usefixtures("no_packages")
def test_auto_never_spends_money() -> None:
    set_credentials("elevenlabs", {"api_key": "k"})
    try:
        with pytest.raises(EngineUnavailableError):
            registry.get_engine("auto")
    finally:
        set_credentials("elevenlabs", {})
    remote = [info for info in registry.list_engines() if info.tier is EngineTier.REMOTE]
    assert remote
    assert not any(info.automatic for info in remote)


@pytest.fixture
def robots(tmp_path: Path) -> None:
    """The voices that come with many systems."""
    for program in ("espeak-ng", "flite"):
        (tmp_path / program).write_text("#!/bin/sh\n")
        (tmp_path / program).chmod(0o755)


@pytest.mark.usefixtures("no_packages", "robots")
def test_auto_takes_the_best_of_what_is_there() -> None:
    assert registry.get_engine("auto").info.id == "flite"


@pytest.mark.usefixtures("no_packages")
def test_auto_takes_voices_for_private_listening_only_when_there_is_nothing_else(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    monkeypatch.setattr("sys.platform", "darwin")
    alone = registry.get_engine("auto")
    assert (alone.info.id, alone.info.private_use) == ("system", True)
    registry._all.cache_clear()
    request.getfixturevalue("robots")
    assert registry.get_engine("auto").info.id == "flite"


@pytest.mark.usefixtures("robots")
def test_auto_prefers_voices_that_only_have_to_be_downloaded_to_a_robot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("recitara.tts.downloads.find_spec", lambda _: object())
    kokoro = registry.get_engine("auto")
    assert kokoro.info.id == "kokoro"
    assert (kokoro.status().available, kokoro.status().fetched_when_needed) == (False, True)


def test_an_engine_that_cannot_read_the_book_says_so_and_names_one_that_can(
    tmp_path: Path,
) -> None:
    (tmp_path / "espeak-ng").write_text("#!/bin/sh\n")
    (tmp_path / "espeak-ng").chmod(0o755)
    with pytest.raises(EngineUnavailableError) as caught:
        registry.get_engine("kokoro", language="de-AT")
    assert "Kokoro cannot read German" in str(caught.value)
    assert "eSpeak NG (ready to use)" in str(caught.value)
    assert "Qwen3-TTS" in str(caught.value)
    assert registry.get_engine("kokoro", language="en-GB").info.id == "kokoro"
    assert registry.get_engine("auto", language="de").info.id == "espeak"


def test_a_language_nobody_reads_is_answered_plainly() -> None:
    with pytest.raises(EngineUnavailableError, match="No speech engine we know reads"):
        registry.get_engine("auto", language="tlh")


def test_every_engine_refuses_a_line_in_a_language_it_does_not_have() -> None:
    voice = EngineVoice(engine="kokoro", params={"blend": {"bf_emma": 1}})
    with pytest.raises(EngineUnavailableError, match="Kokoro cannot read German, only English"):
        registry.get_engine("kokoro").synthesise(SpeechRequest("Guten Tag.", voice, language="de"))


def test_only_engines_that_exist_for_this_system_are_listed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def listed() -> set[str]:
        return {info.id for info in registry.list_engines()}

    assert "system" not in listed()
    assert "pico" in listed()
    monkeypatch.setattr("sys.platform", "darwin")
    assert "system" in listed()
    assert "pico" not in listed()


def test_an_unknown_engine_is_answered_with_the_known_ones() -> None:
    with pytest.raises(EngineUnavailableError, match=r"'festival'.*kokoro.*espeak"):
        registry.get_engine("festival")


def test_installing_something_recitara_cannot_install_says_how() -> None:
    with pytest.raises(EngineUnavailableError, match="apt install espeak-ng"):
        registry.install_engine("espeak")
    with pytest.raises(EngineUnavailableError, match="nothing to remove"):
        registry.remove_engine("espeak")
