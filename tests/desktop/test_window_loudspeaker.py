"""The one loudspeaker of the window. It keeps time even where nothing can be heard."""

import sys
from pathlib import Path

import pytest
from sampled import SampledWindow, wait_until

from recitara.desktop.bridge.loudspeaker import Track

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
    speaker.seek(speaker.duration - 0.3)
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
