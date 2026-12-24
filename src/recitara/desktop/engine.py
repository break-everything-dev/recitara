"""Fonts and the QML engine: what the window, the gallery and the tests have in common."""

import logging
import os
from pathlib import Path

from PySide6.QtCore import QtMsgType, QUrl, qInstallMessageHandler
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickWindow

from recitara.desktop.bridge import known  # noqa: F401 -- gives QML the words it knows
from recitara.desktop.bridge.drawing import Drawings
from recitara.desktop.bridge.prose import Pictures

QML_FOLDER = Path(__file__).parent / "qml"
UI_FOLDER = QML_FOLDER / "Recitara" / "Ui"

_COLLECTOR = "QV4_GC_TIMELIMIT"
"""How long Qt may collect garbage at a time, in milliseconds. 0: until it is done."""

log = logging.getLogger("recitara.desktop.qt")

_LEVELS = {
    QtMsgType.QtDebugMsg: logging.DEBUG,
    QtMsgType.QtInfoMsg: logging.INFO,
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}


def load_fonts() -> None:
    """Make our typefaces known to this program. Call it once there is an application."""
    for file in sorted((UI_FOLDER / "fonts").glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(file)) < 0:
            log.warning("the font %s could not be loaded", file.name)


def prepare_rendering() -> None:
    """Draw letters as the desktop does, sharp at every scale, instead of Qt Quick's own way."""
    QQuickWindow.setTextRenderType(QQuickWindow.TextRenderType.NativeTextRendering)


def log_qt_messages() -> None:
    """Send what Qt has to say to our log."""
    qInstallMessageHandler(lambda kind, _, words: log.log(_LEVELS[kind], words))


def make_engine() -> QQmlEngine:
    """Return an engine that knows ``Recitara.Ui`` and ``Recitara.Bridge``.

    Since 6.8 Qt collects garbage bit by bit. With 6.12.1, a page that is made meanwhile may lose
    what QML has added to one of its objects: all functions of a ``Wheel`` were gone, and the
    panel around it could not be scrolled. That happened in 2 of 24 windows, and in none of 24
    since Qt collects in one go.
    """
    given = os.environ.get(_COLLECTOR)
    os.environ[_COLLECTOR] = given or "0"
    try:
        engine = QQmlEngine()
    finally:
        # Not for the programs that we start.
        if given is None:
            del os.environ[_COLLECTOR]
    furnish(engine)
    return engine


def furnish(engine: QQmlEngine) -> None:
    """Tell an engine where our QML is, and where its pictures come from."""
    engine.addImportPath(str(QML_FOLDER))
    engine.addImageProvider("prose", Pictures())
    engine.addImageProvider("drawing", Drawings())


class BrokenQmlError(Exception):
    """A page has a mistake in it. The message has the place."""


def load(engine: QQmlEngine, file: Path, properties: dict[str, object]) -> object:
    """Create the object a QML file describes."""
    # A child of the engine: what it makes would be taken for dead together with it.
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(file)), engine)
    made = component.createWithInitialProperties(properties)
    if made is None:
        raise BrokenQmlError(component.errorString())
    # QML must not collect what Python holds on to.
    QQmlEngine.setObjectOwnership(made, QQmlEngine.ObjectOwnership.CppOwnership)
    return made
