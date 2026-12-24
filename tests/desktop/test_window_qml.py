"""The QML of the window: its own tests, its listing, and every control in every theme."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from sampled import SampledWindow

from recitara.desktop.engine import UI_FOLDER

HERE = Path(__file__).parent / "qml"


@pytest.mark.parametrize("file", sorted(HERE.glob("tst_*.qml")), ids=lambda file: file.stem)
def test_the_tests_written_in_qml_pass(file: Path, tmp_path: Path) -> None:
    result = tmp_path / "result.txt"
    run = subprocess.run(
        [sys.executable, str(HERE / "run.py"), "-input", str(file), "-o", f"{result},txt"],
        env={**os.environ, "RECITARA_HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    said = result.read_text("utf-8") if result.exists() else run.stdout + run.stderr
    assert run.returncode == 0, said
    assert "QWARN" not in said, said


def test_every_file_is_listed_so_that_others_can_use_it() -> None:
    listed = set((UI_FOLDER / "qmldir").read_text("utf-8").split())
    files = {file.relative_to(UI_FOLDER).as_posix() for file in UI_FOLDER.rglob("*.qml")}
    assert files <= listed


def test_only_modules_we_may_use_are_imported() -> None:
    allowed = {
        "QtCore",
        "QtQuick",
        "QtQuick.Layouts",
        "QtQuick.Templates",
        "QtQuick.Shapes",
        "QtQuick.Dialogs",
        "Recitara.Bridge",
        "Recitara.Ui",
    }
    for file in UI_FOLDER.rglob("*.qml"):
        lines = file.read_text("utf-8").splitlines()
        used = {line.split()[1] for line in lines if line.startswith("import ")}
        assert used <= allowed, file.name


def test_whatever_is_drawn_begins_with_our_own_drawing() -> None:
    """A ``Shape`` of Qt's is painted even where it is out of view; see ``Drawing.qml``."""
    bare = re.compile(r"^\s*(component \w+: )?Shape \{", re.MULTILINE)
    found = {file.name for file in UI_FOLDER.rglob("*.qml") if bare.search(file.read_text("utf-8"))}
    assert found == {"Drawing.qml"}


@pytest.mark.parametrize("theme", ["light", "dark", "desktop"])
def test_every_control_can_be_drawn_in_every_theme(open_window, theme: str, tmp_path) -> None:
    sample: SampledWindow = open_window(theme=theme)
    sample.show("gallery")
    sample.picture(tmp_path / "gallery.png")


def test_the_colours_change_while_the_window_is_open(window) -> None:
    before = window.window.color().name()
    window.preferences.change(theme="dark")
    window.settle()
    assert window.window.color().name() != before


def test_every_symbol_is_there_and_every_one_is_used() -> None:
    desktop = UI_FOLDER.parents[2]
    icons = UI_FOLDER / "Icons.qml"
    drawn = set(re.findall(r'^ +"([\w-]+)": ', icons.read_text("utf-8"), re.MULTILINE))
    files = [file for ending in ("*.qml", "*.py") for file in desktop.rglob(ending)]
    code = "\n".join(file.read_text("utf-8") for file in files if file != icons)
    asked = set(re.findall(r'(?:symbol: |symbol=|Icon \{\s+name: )"([\w-]+)"', code))
    assert asked - drawn == set()
    assert {name for name in drawn if f'"{name}"' not in code} == set()
