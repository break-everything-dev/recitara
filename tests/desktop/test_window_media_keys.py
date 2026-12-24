"""Media keys and the media panel of the desktop, over a D-Bus of our own."""

import shutil
import subprocess
import sys
from collections.abc import Iterator

import pytest
from sampled import SampledWindow, wait_until

GHOST = "the-canterville-ghost"
pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux") or shutil.which("dbus-daemon") is None,
    reason="needs D-Bus",
)
PLAYER = "org.mpris.MediaPlayer2.Player"


class Desktop:
    """What the desktop does with a player: asks how it is, and presses its buttons."""

    def __init__(self) -> None:
        from jeepney import DBusAddress
        from jeepney.io.blocking import open_dbus_connection

        self._player = DBusAddress(
            "/org/mpris/MediaPlayer2", bus_name="org.mpris.MediaPlayer2.recitara"
        )
        self._connection = open_dbus_connection("SESSION")

    def call(self, interface: str, member: str, signature: str | None = None, *body: object):
        from jeepney import new_method_call

        where = self._player.with_interface(interface)
        message = new_method_call(where, member, signature, body)
        return self._connection.send_and_get_reply(message, timeout=60)

    def press(self, button: str, signature: str | None = None, *body: object) -> None:
        self.call(PLAYER, button, signature, *body)

    def now(self) -> dict[str, object]:
        """Every property of the player, or nothing if there is none."""
        answer = self.call("org.freedesktop.DBus.Properties", "GetAll", "s", PLAYER)
        if answer.header.message_type.name == "error":
            return {}
        return {name: value for name, (_, value) in answer.body[0].items()}


@pytest.fixture
def desktop(monkeypatch) -> Iterator[Desktop]:
    command = ["dbus-daemon", "--session", "--nofork", "--print-address=1"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as bus:
        monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", bus.stdout.readline().strip())
        yield Desktop()
        bus.terminate()


@pytest.fixture
def playing(desktop, open_window) -> SampledWindow:
    """A window that plays a chapter, and nobody looks at it."""
    sample = open_window()
    sample.show("listen", GHOST)
    sample.recitara.bridge.book.listen.play_from(60.0)
    wait_until(lambda: sample.hub.loudspeaker.state == "playing", "the sound")
    wait_until(desktop.now, "the player on the bus")
    return sample


def test_the_panel_shows_the_chapter_and_the_book(playing, desktop: Desktop) -> None:
    wait_until(lambda: desktop.now()["PlaybackStatus"] == "Playing", "the state")
    now = desktop.now()
    about = {name: value for name, (_, value) in now["Metadata"].items()}
    assert about["xesam:title"] == "Chapter I"
    assert about["xesam:album"] == "The Canterville Ghost"
    assert about["xesam:artist"] == ["Oscar Wilde"]
    assert about["mpris:length"] == pytest.approx(590_710_000, rel=0.01)
    assert now["Position"] == pytest.approx(60e6, abs=5e6)
    assert (now["CanGoNext"], now["CanGoPrevious"]) == (True, True)


def test_the_keys_of_the_keyboard_steer_the_player(playing, desktop: Desktop) -> None:
    speaker = playing.hub.loudspeaker
    desktop.press("Pause")
    wait_until(lambda: speaker.state == "paused", "the silence")
    wait_until(lambda: desktop.now()["PlaybackStatus"] == "Paused", "the panel")
    desktop.press("Pause")  # A second time changes nothing.
    playing.settle()
    assert speaker.state == "paused"
    desktop.press("PlayPause")
    wait_until(lambda: speaker.state == "playing", "the sound")
    before = speaker.position
    desktop.press("Seek", "x", 30_000_000)
    wait_until(lambda: speaker.position > before + 25, "the later place")
    desktop.press("Next")
    wait_until(lambda: speaker.title == "Chapter II", "the next chapter")
    desktop.press("Stop")
    wait_until(lambda: speaker.state == "idle", "the end")


def test_a_place_in_another_chapter_is_not_gone_to(playing, desktop: Desktop) -> None:
    speaker = playing.hub.loudspeaker
    desktop.press("SetPosition", "ox", "/org/recitara/chapter/7", 300_000_000)
    playing.settle(0.3)
    assert speaker.position < 100
    desktop.press("SetPosition", "ox", "/org/recitara/chapter/0", 300_000_000)
    wait_until(lambda: speaker.position > 299, "the place")


def test_the_panel_brings_the_window_back(playing, desktop: Desktop) -> None:
    playing.has_tray = True
    playing.recitara.keeper.go_to_background()
    assert not playing.window.isVisible()
    desktop.press("PlayPause")
    wait_until(lambda: playing.hub.loudspeaker.state == "paused", "the silence")
    desktop.call("org.mpris.MediaPlayer2", "Raise")
    wait_until(playing.window.isVisible, "the window")


def test_other_programs_get_an_error_for_what_we_do_not_know(playing, desktop: Desktop) -> None:
    answer = desktop.call(PLAYER, "OpenUri", "s", "file:///x")
    assert answer.header.message_type.name == "error"
    assert desktop.now()["PlaybackStatus"] == "Playing"


def test_the_player_leaves_the_panel_when_there_is_nothing_more_to_play(
    playing, desktop: Desktop
) -> None:
    playing.recitara.media_panel._leaving.setInterval(50)
    playing.hub.loudspeaker.stop()
    wait_until(lambda: not desktop.now(), "an empty panel")


def test_without_a_bus_everything_else_works(open_window, monkeypatch) -> None:
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nowhere")
    sample = open_window()
    sample.show("listen", GHOST)
    sample.recitara.bridge.book.listen.playOrPause()
    wait_until(lambda: sample.hub.loudspeaker.state == "playing", "the sound")
