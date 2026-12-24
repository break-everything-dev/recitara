"""The window as a real process: started, started again, told to go."""

import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from recitara.client import ServiceGoneError, connect
from recitara.paths import address_file, logs_dir

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="it cannot be told to go there")

PATIENCE_S = 60


@pytest.fixture
def home(tmp_path: Path, monkeypatch) -> Iterator[Path]:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("QT_QUICK_BACKEND", "software")
    yield tmp_path / "home"
    try:
        connect(start=False).quit(stop_work=True)
    except ServiceGoneError:
        return


def start(*arguments: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "recitara.desktop", *arguments], stderr=subprocess.DEVNULL
    )


def wait_for(happened: Callable[[], object], what: str) -> None:
    deadline = time.monotonic() + PATIENCE_S
    while not happened():
        log = logs_dir() / "window.log"
        assert time.monotonic() < deadline, f"{what}\n{log.read_text() if log.exists() else ''}"
        time.sleep(0.05)


def test_two_starts_make_one_window_that_ends_in_order(home: Path) -> None:
    first, second = start(), start("--page", "settings")
    wait_for(lambda: {first.poll(), second.poll()} != {None}, "one of them has to leave")
    stays, leaves = (first, second) if first.poll() is None else (second, first)
    assert leaves.wait(PATIENCE_S) == 0
    wait_for(address_file().exists, "the window has to start the service")
    assert stays.poll() is None
    assert start("--page", "new").wait(PATIENCE_S) == 0, "a later start finds it, too"
    stays.terminate()
    assert stays.wait(PATIENCE_S) == 0
    said = (logs_dir() / "window.log").read_text("utf-8")
    assert "ERROR" not in said
    assert "Traceback" not in said
    assert connect(start=False).health().pid, "the service outlives the window"
