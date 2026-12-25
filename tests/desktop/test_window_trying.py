"""Speech engines and language models of one's own: trying them, and telling where they are."""

import io
import wave
from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QUrl
from sampled import SampledWindow, wait_until

from recitara.contract.wording.trying import how_fast


@pytest.fixture
def trial(window: SampledWindow):
    """The dialog for trying Kokoro, open."""
    window.show("settings", part="voices")
    row = window.item("EngineRow", engine="kokoro")
    window.click(window.item("Button", inside=row, text="Try your own words…"))
    return window.recitara.bridge.settings.defaults.engine.trial


def test_the_speed_is_compared_with_speaking() -> None:
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(1000)
        sound.writeframes(b"\0\0" * 3000)
    assert how_fast(file.getvalue(), 1.5) == (
        "3.0 s of speech in 1.5 s, loading included (2.0 times as fast as speaking)."
    )


def test_an_engine_says_words_of_ones_own_and_the_recording_can_be_kept(
    window, trial, tmp_path, monkeypatch
) -> None:
    said: list[str] = []
    monkeypatch.setattr(
        "recitara.client.Client.try_engine",
        lambda _, engine, text: said.append(text) or _tone(),
    )
    assert "Try Kokoro" in window.words()
    assert not window.item("Button", text="Save as…").isEnabled()
    area = window.item("TextArea", label="Words to speak")
    window.click(window.item("QQuickTextArea", inside=area))
    window.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    window.type("Good evening.")
    window.press(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    wait_until(lambda: trial.spoken, "the recording")
    assert said == ["Good evening."]
    assert "times as fast as speaking" in window.words()
    trial.save(QUrl.fromLocalFile(str(tmp_path / "evening")))
    wait_until(lambda: "Saved as evening.wav." in window.words(), "the file")
    assert (tmp_path / "evening.wav").read_bytes() == _tone()
    trial.setWords("Good night.")
    assert not trial.spoken


def _tone() -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(8000)
        sound.writeframes(b"\0\0" * 800)
    return file.getvalue()


def test_a_recording_that_cannot_be_written_says_why(window, trial, tmp_path) -> None:
    trial.toggle()
    wait_until(lambda: trial.spoken, "the recording")
    trial.save(QUrl.fromLocalFile(str(Path(tmp_path) / "nowhere" / "a.wav")))
    wait_until(lambda: "could not be written" in window.words(), "the reason")


def test_words_that_leave_this_computer_are_announced(window, trial) -> None:
    assert trial.note == ""
    trial.open("elevenlabs")
    assert trial.note == "The words are sent to ElevenLabs, which may cost a little."


def test_a_server_of_ones_own_is_told_how_much_it_can_take_in(window) -> None:
    client = window.served.client
    client.update_config({"llm_provider": "openai-compatible"})
    window.show("settings", part="reading")
    field = window.item("TextField", label="Context size, in tokens")
    assert "How much text the language model can take in at once" in window.words()
    typed = window.item("QQuickTextField", inside=field)
    window.click(typed)
    window.type("12")
    window.press(Qt.Key.Key_Return)
    assert "“12” does not fit. It takes a whole number from 1024 upwards" in window.words()
    window.click(typed)
    window.type("32768")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: client.config().llm_context_tokens == 32768, "the size")
    window.recitara.bridge.settings.defaults.model.chooseReader("relay")
    wait_until(lambda: client.config().llm_provider == "relay", "the other reader")
    assert client.config().llm_context_tokens is None
    window.settle()
    assert not window.items("TextField", label="Context size, in tokens")


def test_what_is_said_about_a_server_while_making_a_book_does_not_mix_with_another(window) -> None:
    client = window.served.client
    client.update_config(
        {"llm_provider": "ollama", "llm_model": "small", "llm_base_url": "http://a"}
    )
    window.show("make", "frankenstein")
    choice = window.recitara.bridge.book.make.model
    choice.chooseReader("openai-compatible")
    choice.saveContext("4096")
    wait_until(lambda: client.config().llm_context_tokens == 4096, "the size")
    now = client.config()
    assert (now.llm_provider, now.llm_model, now.llm_base_url) == ("openai-compatible", "", "")


def test_a_speech_server_has_a_model_beside_its_address(window) -> None:
    window.show("settings", part="voices")
    field = window.item("TextField", label="Model of the speech server")
    window.click(window.item("QQuickTextField", inside=field))
    window.type("kokoro")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: window.served.client.config().speech_model == "kokoro", "the model")
