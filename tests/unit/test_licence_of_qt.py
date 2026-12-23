"""Qt is ours to use under the LGPL. Some of its parts are only under the GPL, and stay out."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
UNDER_THE_LGPL = {
    *("QtCore", "QtDBus", "QtGui", "QtMultimedia", "QtNetwork", "QtQml", "QtQuick", "QtSvg"),
    *("QtWidgets", "QtTest", "QtQuickTest"),
    *("QtQuick.Dialogs", "QtQuick.Layouts", "QtQuick.Shapes", "QtQuick.Templates"),
}
"""Before you add one, look it up at https://doc.qt.io/qt-6/qtmodules.html: Charts, Graphs,
Data Visualization, Virtual Keyboard and Quick 3D, for instance, are not."""


def used(folder: str, ending: str, pattern: str) -> set[str]:
    files = [*(ROOT / "src").rglob(ending), *(ROOT / folder).rglob(ending)]
    assert files
    return {
        name
        for file in files
        for name in re.findall(pattern, file.read_text("utf-8"), re.MULTILINE)
    }


def test_only_the_parts_of_qt_under_the_lgpl_are_used() -> None:
    python = used("tests", "*.py", r"^\s*(?:from|import) PySide6(?:\.| import )(\w+)")
    qml = used("tests", "*.qml", r"^import (Qt[\w.]*)")
    assert "QtQuick" in python & qml
    assert python | qml <= UNDER_THE_LGPL
