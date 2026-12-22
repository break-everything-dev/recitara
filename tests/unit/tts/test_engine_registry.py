from collections.abc import Iterator
from pathlib import Path

import pytest

from recitara.domain.engine import EngineTier
from recitara.ports import EngineUnavailableError, SpeechEngine
from recitara.tts import registry
from recitara.tts.credentials import set_credentials


@pytest.fixture(autouse=True)
def _nothing_installed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """A computer with no programs on the PATH and an empty Recitara folder."""
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr("sys.platform", "linux")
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


def test_auto_explains_what_to_run_when_nothing_is_installed() -> None:
    with pytest.raises(EngineUnavailableError, match="recitara engines install kokoro"):
        registry.get_engine("auto")


def test_auto_never_spends_money() -> None:
    set_credentials("elevenlabs", {"api_key": "k"})
    try:
        with pytest.raises(EngineUnavailableError):
            registry.get_engine("auto")
    finally:
        set_credentials("elevenlabs", {})
    remote = {info.id for info in registry.list_engines() if info.tier is EngineTier.REMOTE}
    assert not remote & set(registry._AUTOMATIC)


def test_auto_takes_the_best_of_what_is_there(tmp_path: Path) -> None:
    for program in ("espeak-ng", "flite"):
        (tmp_path / program).write_text("#!/bin/sh\n")
        (tmp_path / program).chmod(0o755)
    assert registry.get_engine("auto").info.id == "flite"


def test_an_unknown_engine_is_answered_with_the_known_ones() -> None:
    with pytest.raises(EngineUnavailableError, match=r"'festival'.*kokoro.*espeak"):
        registry.get_engine("festival")


def test_installing_something_recitara_cannot_install_says_how() -> None:
    with pytest.raises(EngineUnavailableError, match="apt install espeak-ng"):
        registry.install_engine("espeak")
    with pytest.raises(EngineUnavailableError, match="nothing to remove"):
        registry.remove_engine("espeak")
