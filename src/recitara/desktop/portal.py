"""The file dialogs of the desktop itself, on Linux.

Qt for Python knows the colours of the desktops but brings none of their dialogs. All of them
offer theirs through the desktop portal, which Qt can use if it is told to.
"""

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QLibraryInfo

_THEME = "QT_QPA_PLATFORMTHEME"
_SERVICE = "dbus-1/services/org.freedesktop.portal.Desktop.service"


@contextmanager
def desktop_dialogs() -> Iterator[None]:
    """Have an application that is made meanwhile use the dialogs of the desktop.

    The variable goes away again: a file manager that we start would take it for its own.
    """
    if not _helps():
        yield
        return
    os.environ[_THEME] = "xdgdesktopportal"
    try:
        yield
    finally:
        del os.environ[_THEME]


def _helps() -> bool:
    """Whether there is a portal, and nothing better. Without one, Qt draws its own dialogs."""
    if not sys.platform.startswith("linux") or os.environ.get(_THEME):
        return False
    themes = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / "platformthemes"
    if any(themes.glob("*KDEPlasma*")):  # Qt from the distribution, with everything of KDE's.
        return False
    folders = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return any((Path(folder) / _SERVICE).exists() for folder in folders.split(":") if folder)
