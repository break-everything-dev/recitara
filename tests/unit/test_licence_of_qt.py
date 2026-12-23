"""Qt is ours to use under the LGPL. Some of its parts are only under the GPL, and stay out.

What QML may import is in ``tests/desktop/test_window_qml.py``.
"""

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
UNDER_THE_LGPL = {
    *("QtCore", "QtDBus", "QtGui", "QtMultimedia", "QtNetwork", "QtQml", "QtQuick", "QtSvg"),
    *("QtWidgets", "QtTest", "QtQuickTest"),
}
"""Before you add one, look it up at https://doc.qt.io/qt-6/qtmodules.html: Charts, Graphs,
Data Visualization, Virtual Keyboard and Quick 3D, for instance, are not."""


def test_only_the_parts_of_qt_under_the_lgpl_are_used() -> None:
    files = [file for folder in ("src", "tests") for file in (ROOT / folder).rglob("*.py")]
    imported = re.compile(r"^\s*(?:from|import) PySide6(?:\.| import )(\w+)", re.MULTILINE)
    used = {name for file in files for name in imported.findall(file.read_text("utf-8"))}
    assert "QtQuick" in used
    assert used <= UNDER_THE_LGPL
