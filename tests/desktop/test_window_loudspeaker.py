"""The one loudspeaker of the window. It keeps time even where nothing can be heard."""

import sys
from pathlib import Path

import pytest
from sampled import SampledWindow, wait_until

from recitara.client import Client
from recitara.contract.services import EngineEntry
from recitara.desktop.bridge.loudspeaker import Track
from recitara.domain.engine import EngineStatus
from recitara.ports import EngineUnavailableError

GHOST = "the-canterville-ghost"
pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="needs a sound system on other computers"
)


@pytest.fixture
def ended() -> list[bool]:
    return []


@pytest.fixture
def chapter(ended: list[bool]) -> Track:
    return Track(
        "chapter 0",
        lambda client: Path(client.audio(GHOST, 0).path),
        title="Chapter I",
        on_end=lambda: ended.append(True),
    )


def test_a_chapter_plays_pauses_and_ends(window: SampledWindow, chapter, ended) -> None:
    speaker = window.hub.loudspeaker
    speaker.toggle(chapter)
    assert speaker.stateOf("chapter 0") == "loading"
    wait_until(lambda: speaker.state == "playing", "the sound")
    assert speaker.duration > 500
    speaker.toggle(chapter)
    wait_until(lambda: speaker.state == "paused", "the silence")
    speaker.toggle(chapter)
    speaker.seek(speaker.duration)
    wait_until(lambda: ended, "the end")
    assert (speaker.state, speaker.track) == ("idle", "")


def test_the_spine_keeps_a_chapter_within_reach(window: SampledWindow, chapter) -> None:
    window.hub.loudspeaker.toggle(chapter)
    window.show("cast", GHOST)
    wait_until(lambda: window.items("IconButton", label="Pause"), "the small player")
    window.click(window.item("IconButton", label="Pause"))
    wait_until(lambda: window.hub.loudspeaker.state == "paused", "the silence")


def test_another_sound_ends_the_one_before(window: SampledWindow, chapter) -> None:
    speaker = window.hub.loudspeaker
    speaker.toggle(chapter)
    line = Track("line", lambda client: client.preview(GHOST, 0, "c0-p1-s0"))
    speaker.toggle(line)
    wait_until(lambda: speaker.stateOf("line") == "playing", "the line")
    assert speaker.stateOf("chapter 0") == "idle"
    speaker.stop()


def test_a_sound_that_cannot_be_made_says_why(window: SampledWindow) -> None:
    window.hub.loudspeaker.play(Track("none", lambda client: client.preview(GHOST, 0, "nobody")))
    wait_until(lambda: window.hub.notices.rows.rows, "the reason")
    assert window.hub.loudspeaker.state == "idle"


def test_voices_that_are_missing_can_be_fetched_with_one_click(
    window: SampledWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def say(_: object) -> bytes:
        raise EngineUnavailableError("The voices of Pocket TTS are not on this computer yet.")

    def engines(client: Client) -> list[EngineEntry]:
        coming = EngineStatus(available=False, fetched_when_needed=True)
        return [
            e.model_copy(update={"status": coming}) if e.info.id == "pocket" else e
            for e in listed(client)
        ]

    listed = Client.engines
    monkeypatch.setattr(Client, "engines", engines)
    notices = window.hub.notices
    window.hub.loudspeaker.play(Track("a voice", say))
    wait_until(lambda: notices.rows.rows, "the offer")
    offer = notices.rows.rows[0]
    assert (offer["action"], offer["problem"]) == ("Download them now", False)
    assert "They are 1.2 GB from huggingface.co, pypi.org and " in offer["text"]

    window.click(window.item("Link", text="Download them now"))
    wait_until(lambda: "You can hear them now." in window.words(), "the voices")
    monkeypatch.undo()
    ready = {e.info.id for e in window.served.client.engines() if e.status.available}
    assert "pocket" in ready


def test_a_sound_goes_on_when_its_device_is_pulled_out(window: SampledWindow, chapter) -> None:
    speaker = window.hub.loudspeaker
    speaker.toggle(chapter)
    wait_until(lambda: speaker.state == "playing" and speaker.position > 0, "the sound")
    before, player = speaker.position, speaker._player
    output = player._output
    player._moved_at = 0.0  # As if nothing had been heard for a long time.
    player._do_not_stand_still()
    assert player._output is not output
    wait_until(lambda: speaker.position > before + 0.5, "it to go on")
    assert speaker.state == "playing"


def test_the_volume_is_remembered_and_silence_does_not_forget_it(window, chapter) -> None:
    speaker = window.hub.loudspeaker
    speaker.toggle(chapter)
    wait_until(lambda: speaker.state == "playing", "the sound")
    speaker.setVolume(0.5)
    speaker.toggleMuted()
    assert speaker._player._output.volume() == 0
    speaker.toggleMuted()
    assert 0 < speaker._player._output.volume() < 0.5  # The ear hears that as half.
    wait_until(lambda: window.preferences.value.volume == 0.5, "it to be saved")


def test_without_a_sound_device_the_listener_is_told_once(window, chapter, monkeypatch) -> None:
    monkeypatch.setattr("recitara.desktop.bridge.player.Player.mute", True)
    speaker = window.hub.loudspeaker
    speaker.toggle(chapter)
    wait_until(lambda: "No sound device was found" in window.words(), "the hint")
    window.hub.notices.dismiss(window.hub.notices.rows.rows[0]["key"])
    speaker.toggle(chapter)
    wait_until(lambda: speaker.state == "paused", "the silence")
    speaker.toggle(chapter)
    wait_until(lambda: speaker.state == "playing", "the sound")
    assert not window.hub.notices.rows.rows


def test_without_the_sound_library_everything_else_works(window, chapter, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "PySide6.QtMultimedia", None)
    window.hub.loudspeaker.toggle(chapter)
    wait_until(lambda: "lacks something Qt needs to play sound" in window.words(), "the reason")
    assert window.hub.loudspeaker.state == "idle"


def test_a_damaged_file_says_so_instead_of_playing_for_ever(window, tmp_path: Path) -> None:
    file = tmp_path / "broken.flac"
    file.write_bytes(b"nonsense" * 100)
    window.hub.loudspeaker.play(Track("broken", lambda _: file))
    wait_until(lambda: "This sound could not be played." in window.words(), "the reason")
    assert window.hub.loudspeaker.state == "idle"
