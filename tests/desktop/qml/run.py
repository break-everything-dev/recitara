"""Runs the QML tests of this folder. ``test_window_qml.py`` starts it in a process of its own.

QT_QPA_PLATFORM=offscreen uv run python tests/desktop/qml/run.py -input tests/desktop/qml
"""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Slot
from PySide6.QtQml import QQmlEngine
from PySide6.QtQuickTest import QUICK_TEST_MAIN_WITH_SETUP

from recitara.desktop import gallery  # noqa: F401 -- gives QML the types of Recitara.Bridge
from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.engine import furnish, load_fonts
from recitara.desktop.preferences import PreferenceStore

os.environ.setdefault("QV4_GC_TIMELIMIT", "0")  # See ``make_engine``.
kept: list[object] = []


class Setup(QObject):
    """Prepares the engine that every test file gets."""

    @Slot(QQmlEngine)
    def qmlEngineAvailable(self, engine: QQmlEngine) -> None:  # noqa: N802
        if not kept:
            load_fonts()
            # There is no such file, so these are the preferences of a new user.
            kept.append(Appearance(PreferenceStore(Path(__file__).parent / "window.json")))
        furnish(engine)


sys.exit(QUICK_TEST_MAIN_WITH_SETUP("recitara", Setup, sys.argv))
