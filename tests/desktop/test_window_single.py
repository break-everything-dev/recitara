"""One window per data folder, and the entry in the menu that starts it."""

import configparser
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from sampled import wait_until

from recitara.desktop.menu_entry import add_menu_entry, remove_menu_entry
from recitara.desktop.single import Doorbell, become_the_one, knock
from recitara.ports import RecitaraError


def second_start(home: Path, book: str = "", **environment: str) -> subprocess.Popen:
    """Start the program once more. In a process of its own: only so do the two not share a lock."""
    script = (
        "import sys; from pathlib import Path; from recitara.desktop.single import knock; "
        "sys.exit(0 if knock(Path(sys.argv[1]), sys.argv[2]) else 1)"
    )
    return subprocess.Popen(
        [sys.executable, "-c", script, str(home), book], env={**os.environ, **environment}
    )


def test_a_second_start_finds_the_first_and_says_which_book(app, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_ACTIVATION_TOKEN", "old")
    bell = Doorbell(tmp_path)
    rung: list[str] = []
    bell.rung.connect(rung.append)
    second = second_start(tmp_path, "emma", XDG_ACTIVATION_TOKEN="from the menu")
    wait_until(lambda: second.poll() is not None, "the second start")
    assert (rung, second.returncode) == (["emma"], 0)
    assert os.environ["XDG_ACTIVATION_TOKEN"] == "from the menu"
    bell.close()


@pytest.mark.parametrize("words", [b"", b"what?\n", b'{"book": "emma"}\n'])
def test_the_window_says_it_is_coming_only_when_it_has_understood(app, tmp_path, words) -> None:
    bell = Doorbell(tmp_path)
    rung: list[str] = []
    bell.rung.connect(rung.append)
    script = (
        "import sys; from pathlib import Path; from PySide6.QtNetwork import QLocalSocket; "
        "from recitara.desktop import single; line = QLocalSocket(); "
        "line.connectToServer(single._name(Path(sys.argv[1]))); line.waitForConnected(5000); "
        f"line.write({words!r}); line.waitForBytesWritten(1000); "
        "sys.exit(3 if single._line_from(line) else 0)"
    )
    other = subprocess.Popen([sys.executable, "-c", script, str(tmp_path)])
    wait_until(lambda: other.poll() is not None, "the one who mumbles")
    assert (rung, other.returncode) == ([], 0)
    bell.close()


def starts(home: Path) -> subprocess.Popen:
    """Start what decides whether there will be a window, and say 1 if there will."""
    script = (
        "import sys; from pathlib import Path; from recitara.desktop.single import become_the_one; "
        "sys.exit(0 if become_the_one(Path(sys.argv[1]), 'emma') is None else 1)"
    )
    return subprocess.Popen([sys.executable, "-c", script, str(home)])


def test_two_quick_clicks_make_one_window(app, tmp_path) -> None:
    first = become_the_one(tmp_path, "")
    assert first is not None
    second = starts(tmp_path)
    # The first is still loading its pages. The second must not take that for an empty place.
    with pytest.raises(subprocess.TimeoutExpired):
        second.wait(1.5)
    bell = Doorbell(tmp_path)
    rung: list[str] = []
    bell.rung.connect(rung.append)
    wait_until(lambda: second.poll() is not None, "the second start")
    assert (rung, second.returncode) == (["emma"], 0)
    bell.close()
    first.release()


def test_a_window_that_is_just_leaving_makes_room(app, tmp_path) -> None:
    first = become_the_one(tmp_path, "")
    assert first is not None
    second = starts(tmp_path)
    with pytest.raises(subprocess.TimeoutExpired):
        second.wait(1.0)
    first.release()
    assert second.wait(60) == 1


def test_a_window_that_hangs_does_not_stand_in_the_way(app, tmp_path, monkeypatch) -> None:
    first = become_the_one(tmp_path, "")
    assert first is not None
    monkeypatch.setattr("recitara.desktop.single._START_S", 0.1)
    assert become_the_one(tmp_path, "") is not None
    first.release()


def test_nobody_answers_for_another_data_folder(app, tmp_path) -> None:
    bell = Doorbell(tmp_path / "one")
    assert not knock(tmp_path / "two", "")
    bell.close()


def test_a_window_that_crashed_does_not_stand_in_the_way(app, tmp_path) -> None:
    script = (
        "import os, sys; from pathlib import Path; from PySide6.QtCore import QCoreApplication; "
        "from recitara.desktop.single import Doorbell; app = QCoreApplication([]); "
        "bell = Doorbell(Path(sys.argv[1])); os._exit(1)"
    )
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], check=False)
    assert not knock(tmp_path, "")
    bell = Doorbell(tmp_path)
    second = second_start(tmp_path)
    wait_until(lambda: second.poll() is not None, "the second start")
    assert second.returncode == 0
    bell.close()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="menus are made for Linux")
def test_the_menu_entry_starts_the_window_and_can_be_taken_away(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.delenv("RECITARA_HOME", raising=False)
    file = add_menu_entry()
    entry = configparser.ConfigParser(interpolation=None)
    entry.optionxform = str
    entry.read(file, encoding="utf-8")
    main = entry["Desktop Entry"]
    assert (main["Name"], main["Type"], main["Icon"]) == ("Recitara", "Application", "recitara")
    for action in main["Actions"].strip(";").split(";"):
        assert entry[f"Desktop Action {action}"]["Exec"].startswith(main["Exec"])
    program = shlex.split(main["Exec"].replace("%%", "%"))[0]
    assert os.access(program, os.X_OK)
    assert (tmp_path / "icons/hicolor/scalable/apps/recitara.svg").exists()
    assert remove_menu_entry()
    assert not file.exists()
    assert not remove_menu_entry()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="menus are made for Linux")
def test_the_menu_entry_opens_the_library_of_a_folder_of_ones_own(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RECITARA_HOME", "my books")
    entry = configparser.ConfigParser(interpolation=None)
    entry.read(add_menu_entry(), encoding="utf-8")
    for section in entry.sections():
        words = shlex.split(entry[section]["Exec"].replace("%%", "%"))
        assert words[:2] == ["env", f"RECITARA_HOME={tmp_path / 'my books'}"]
        assert os.access(words[2], os.X_OK)


def test_elsewhere_the_menu_entry_says_what_to_do_instead(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(RecitaraError, match="only be made on Linux"):
        add_menu_entry()
