"""Shared by all tests of the window: the real thing without a screen, on a sample shelf."""

import gc
import os
import shutil
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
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
# No test may touch the credential store of whoever runs it, nor may a service that a test starts.
os.environ["RECITARA_KEY_STORE"] = "off"
if sys.platform == "darwin":
    # Without a screen, Qt asks for a typeface called "Sans Serif", which macOS does not have.
    os.environ["QT_LOGGING_RULES"] = "qt.qpa.fonts.warning=false"

from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtWidgets import QApplication
from sample_shelf import build_shelf
from sampled import SampledWindow
from served import TOKEN, give_back, whereabouts

from recitara.desktop.app import make_application
from recitara.llm import relay
from recitara.project import ffmpeg
from recitara.service.app import make_routes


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
    made = make_application(["recitara-window"])
    # Every window collects the garbage when it closes. It need not look through what stays to the
    # end: all modules, and the routes of the service.
    give_back(make_routes(TOKEN))
    gc.collect()
    gc.freeze()
    return made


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


@contextmanager
def _windows(home: Path, shelf: Path) -> Iterator[OpenWindow]:
    """Open windows on a shelf of their own, and leave nothing of them behind."""
    opened: list[SampledWindow] = []
    # A lasting window can still be open: the tests are shared out among processes, and one that
    # has nothing left to do takes over tests that stand further up.
    others = set(threading.enumerate())

    def make(state: str = "shelf", **options: object) -> SampledWindow:
        if state not in {"empty", "damaged"} and not home.exists():
            shutil.copytree(shelf, home, copy_function=_link)
        home.mkdir(exist_ok=True)
        opened.append(SampledWindow(home, state=state, **options))
        return opened[-1]

    with pytest.MonkeyPatch.context() as surroundings:
        surroundings.setenv("RECITARA_HOME", str(home))
        surroundings.setattr(ffmpeg, "missing", lambda: "")  # Nothing here is a real recording.
        surroundings.setattr(relay, "_POLL_S", 0.05)  # Nobody is typing an answer.
        yield make
        for window in opened:
            window.close()
    # Nobody may go on listening to a service that is gone.
    ours = set(threading.enumerate()) - others
    listeners = [thread for thread in ours if thread.name == "events"]
    for thread in listeners:
        thread.join(30)
    assert not any(thread.is_alive() for thread in listeners), whereabouts()


@pytest.fixture
def open_window(
    app: QApplication, tmp_path: Path, shelf: Path, qt_messages: list[str]
) -> Iterator[OpenWindow]:
    """Open windows on a shelf of their own. Fails the test if Qt has complained."""
    with _windows(tmp_path / "home", shelf) as make:
        yield make
    assert not qt_messages


@pytest.fixture(scope="session")
def lasting_window(
    app: QApplication, shelf: Path, tmp_path_factory: pytest.TempPathFactory
) -> Callable[..., AbstractContextManager[SampledWindow]]:
    """Open a window for many tests that only look: ``with lasting_window(theme="dark") as …``.

    To open one takes longer than to look at a page. Whoever changes anything needs their own.
    """

    @contextmanager
    def make(**options: object) -> Iterator[SampledWindow]:
        with _windows(tmp_path_factory.mktemp("lasting") / "home", shelf) as open_one:
            yield open_one(**options)

    return make


@pytest.fixture
def window(open_window: OpenWindow) -> SampledWindow:
    """The window with its library open."""
    sample = open_window()
    sample.show("library")
    return sample
