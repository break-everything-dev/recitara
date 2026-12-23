"""Shows every control in every state: ``python -m recitara.desktop.gallery``.

Look here before building one of your own, and look at it after changing one.
"""

import argparse
import sys

from PySide6.QtCore import QObject, Slot
from PySide6.QtQml import QmlElement, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow

from recitara.desktop.bridge.books import binding_of
from recitara.desktop.bridge.notices import Notices
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.engine import UI_FOLDER, load, make_engine

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_TITLES = (
    ("Emma", "Jane Austen"),
    ("The Canterville Ghost", "Oscar Wilde"),
    ("Middlemarch", "George Eliot"),
    ("The War of the Worlds", "H. G. Wells"),
    ("Frankenstein; Or, The Modern Prometheus", "Mary Wollstonecraft Shelley"),
    ("The Strange Case of Dr Jekyll and Mr Hyde", "Robert Louis Stevenson"),
    ("Dracula", "Bram Stoker"),
    ("Persuasion", "Jane Austen"),
)


@QmlElement
@QmlUncreatable("Only for the gallery.")
class GalleryBridge(QObject):
    """What the gallery needs from Python."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._notices = Notices(self)

    @Property(Notices, constant=True)
    def notices(self) -> QObject:
        """Messages, to try them out."""
        return self._notices

    @Property("QVariantList", constant=True)
    def covers(self) -> list[dict[str, object]]:
        """Books that have no cover."""
        return [{"binding": binding_of(title), "author": author} for title, author in _TITLES]

    @Slot(bool)
    def tell(self, problem: bool) -> None:
        """Say something in the corner."""
        if problem:
            self._notices.problem("The disk is full. Free some space and start again.")
        else:
            self._notices.tell("“Emma” is in the trash folder.", "Take it back", lambda: None)


def show_in(window: QQuickWindow, engine: QQmlEngine) -> None:
    """Lay the gallery over a window. For pictures."""
    bridge = GalleryBridge(window)
    page = load(engine, UI_FOLDER / "pages" / "GalleryPage.qml", {"bridge": bridge})
    assert isinstance(page, QQuickItem)
    root = window.contentItem()
    page.setParent(window)
    page.setParentItem(root)
    page.setZ(10)

    def fill() -> None:
        page.setSize(root.size())

    root.widthChanged.connect(fill)
    root.heightChanged.connect(fill)
    fill()


def main() -> int:
    """Open the gallery in a window of its own."""
    from recitara.desktop.app import make_application
    from recitara.desktop.bridge.appearance import Appearance
    from recitara.desktop.preferences import PreferenceStore, ThemeChoice

    parser = argparse.ArgumentParser(description="Every control of the window.")
    parser.add_argument("--theme", choices=[t.value for t in ThemeChoice], default="system")
    options = parser.parse_args()
    app = make_application(sys.argv[:1])
    app.setQuitOnLastWindowClosed(True)
    preferences = PreferenceStore()
    preferences.value = preferences.value.model_copy(update={"theme": ThemeChoice(options.theme)})
    appearance = Appearance(preferences)
    engine = make_engine()
    window = QQuickWindow()
    window.setTitle("Gallery – Recitara")
    window.resize(1200, 860)
    show_in(window, engine)
    window.show()
    code = app.exec()
    window.deleteLater()
    del appearance
    return code


if __name__ == "__main__":
    sys.exit(main())
