"""Shared by all tests of the window: the real thing without a screen, on a sample shelf."""

import os
import shutil
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

# Before anything loads Qt. Nothing may depend on the screen of whoever runs the tests.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
os.environ["QT_SCALE_FACTOR"] = "1"
# Without a screen, Qt on Windows looks for fonts in a folder of its own that does not exist.
os.environ["QT_QPA_FONTDIR"] = str(
    Path(__file__).parents[2] / "src/recitara/desktop/qml/Recitara/Ui/fonts"
)
os.environ.pop("XDG_CURRENT_DESKTOP", None)

from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtWidgets import QApplication
from sample_shelf import build_shelf
from sampled import SampledWindow

from recitara.desktop.app import make_application


def _link(source: str, target: str) -> None:
    """Share a file instead of copying it. The store never writes into a file, it replaces it."""
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


OpenWindow = Callable[..., SampledWindow]


@pytest.fixture(scope="session")
def app() -> QApplication:
    """The one application of all tests. Qt does not survive the end of one and a second one."""
    return make_application(["recitara-window"])


@pytest.fixture(scope="session")
def shelf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A data folder with books. Copy it before changing anything."""
    home = tmp_path_factory.mktemp("shelf")
    build_shelf(home)
    return home


_WITHOUT_A_SCREEN = (
    "systemTrayWindowChanged",
    "does not support raise()",
    "PulseAudio",
    "No audio device",
    "Immediate exit requested",
)
"""What Qt says because there is no tray, no stack of windows, and no loudspeaker. The last one is
its word for a sound that was stopped before its file was open."""

_NOT_ABOUT_US = ("QUnifiedTimer::stopAnimationDriver",)
"""Qt about its own clock for animations, which nothing of ours touches. It comes now and then on a
busy machine, with no test in particular, and nothing is amiss afterwards."""


@pytest.fixture
def qt_messages() -> Iterator[list[str]]:
    """What Qt complains about. A window that works has nothing to complain about."""
    said: list[str] = []

    def hear(kind: QtMsgType, _: object, words: str) -> None:
        harmless = any(part in words for part in (*_WITHOUT_A_SCREEN, *_NOT_ABOUT_US))
        if kind not in {QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg} and not harmless:
            said.append(words)

    before = qInstallMessageHandler(hear)
    yield said
    qInstallMessageHandler(before)


@pytest.fixture
def open_window(
    app: QApplication, tmp_path: Path, shelf: Path, monkeypatch, qt_messages: list[str]
) -> Iterator[OpenWindow]:
    """Open windows on a shelf of their own. Fails the test if Qt has complained."""
    home = tmp_path / "home"
    monkeypatch.setenv("RECITARA_HOME", str(home))
    opened: list[SampledWindow] = []

    def make(state: str = "shelf", **options: object) -> SampledWindow:
        if state not in {"empty", "damaged"} and not home.exists():
            shutil.copytree(shelf, home, copy_function=_link)
        home.mkdir(exist_ok=True)
        opened.append(SampledWindow(home, state=state, **options))
        return opened[-1]

    yield make
    for window in opened:
        window.close()
    # Nobody may go on listening to a service that is gone.
    listeners = [thread for thread in threading.enumerate() if thread.name == "events"]
    for thread in listeners:
        thread.join(5)
    assert not any(thread.is_alive() for thread in listeners)
    assert not qt_messages


@pytest.fixture
def window(open_window: OpenWindow) -> SampledWindow:
    """The window with its library open."""
    sample = open_window()
    sample.show("library")
    return sample
