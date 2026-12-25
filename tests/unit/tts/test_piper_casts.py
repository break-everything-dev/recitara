"""Piper's ordinary cast has clear terms; the large American one has to be asked for by name."""

from pathlib import Path

import pytest

from recitara.domain.evidence import Attributed
from recitara.domain.voice import EngineVoice, Gender, VoiceDesign
from recitara.ports import EngineUnavailableError, SpeechRequest
from recitara.tts import downloads
from recitara.tts.piper import PiperEngine, PiperLargeCastEngine

RESEARCH = "en_US-libritts_r-medium"


@pytest.fixture(autouse=True)
def models(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(downloads, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(downloads, "find_spec", lambda name: object())
    return tmp_path


def put(folder: Path, *names: str) -> None:
    for name in names:
        (folder / f"{name}.onnx").touch()
        (folder / f"{name}.onnx.json").touch()


def models_of(engine: PiperEngine) -> set[str]:
    return {card.id.split("/")[0] for card in engine.voices()}


def test_nobody_gets_a_voice_with_unclear_terms_unasked() -> None:
    ordinary, large = PiperEngine(), PiperLargeCastEngine()
    assert RESEARCH not in models_of(ordinary)
    assert not any(RESEARCH in file.name for file in ordinary.files)
    assert RESEARCH in models_of(large)
    assert ordinary.info.automatic
    assert not large.info.automatic
    assert "research" in large.info.licence
    american = VoiceDesign(gender=Attributed(value=Gender.MALE), accent=Attributed(value="en-US"))
    taken: list[EngineVoice] = []
    for _ in range(6):
        taken.append(ordinary.cast_voice(american, taken=taken))
    assert RESEARCH not in {voice.params["voice"] for voice in taken}
    assert len({(v.params["voice"], v.params["speaker"]) for v in taken}) == 6


def test_an_older_installation_stays_ready_and_offers_what_it_has(models: Path) -> None:
    put(models, "en_GB-vctk-medium", RESEARCH)
    engine = PiperEngine()
    assert engine.status().available
    assert models_of(engine) == {"en_GB-vctk-medium"}
    put(models, "en_US-norman-medium")
    assert models_of(engine) == {"en_GB-vctk-medium", "en_US-norman-medium"}


def test_a_book_that_already_has_such_a_voice_is_told_how_to_get_it(models: Path) -> None:
    put(models, "en_GB-vctk-medium")
    voice = EngineVoice(engine="piper", params={"voice": RESEARCH, "speaker": "6359"})
    with pytest.raises(EngineUnavailableError, match="engines install piper-libritts"):
        PiperEngine().synthesise(SpeechRequest(text="Good evening.", voice=voice))


def test_removing_one_cast_leaves_the_other_able_to_speak(models: Path) -> None:
    put(models, "en_GB-vctk-medium", "en_US-norman-medium", RESEARCH)
    PiperEngine().remove()
    assert PiperLargeCastEngine().status().available
    assert not (models / "en_US-norman-medium.onnx").exists()
    PiperLargeCastEngine().remove()
    assert list(models.iterdir()) == []


def test_every_model_comes_from_a_fixed_revision() -> None:
    for file in (*PiperEngine.files, *PiperLargeCastEngine.files):
        assert "/resolve/main/" not in file.url
        assert len(file.sha256) == 64
