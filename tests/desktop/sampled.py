"""The window on the sample shelf: the real thing in one process, for tests and pictures."""

import sys
import time
from collections.abc import Callable
from pathlib import Path

sys.path.append(str(Path(__file__).parents[1] / "integration"))
sys.path.append(str(Path(__file__).parents[1]))

from PySide6.QtCore import Q_ARG, QCoreApplication, QEvent, QMetaObject, QPointF, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtTest import QTest
from sample_shelf import build_shelf, sample_tools
from served import PATIENCE_S, Served, whereabouts

from key_vaults import Drawer
from recitara.client import Client
from recitara.contract.jobs import JobKind
from recitara.desktop.app import RecitaraWindow, make_application
from recitara.desktop.bridge.link import LinkState
from recitara.desktop.bridge.navigation import Place
from recitara.desktop.preferences import PreferenceStore
from recitara.project.config import ConfigStore
from recitara.project.jobs import JobRunner
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio

_REST_S = 0.06
"""How long nothing may happen before a page has come to rest. The slowest timer that is part of
building one takes 50 ms."""

_open: list["SampledWindow"] = []


def wait_until(happened: Callable[[], object], what: str = "it", patience: float = PATIENCE_S):
    """Let Qt work until something is true, and return it.

    If it never is, the test says what the windows showed and what their services were doing.
    """
    deadline = time.monotonic() + patience
    while not (result := happened()):
        if time.monotonic() > deadline:
            seen = "\n".join(window.report() for window in _open) or whereabouts()
            raise AssertionError(f"waited {patience:.0f} s for {what} in vain\n{seen}")
        QCoreApplication.processEvents()
        time.sleep(0.002)
    return result


def is_kind(item: QQuickItem, kind: str) -> bool:
    """Whether something on the page is made by a certain QML file."""
    return item.metaObject().className().split("_QML")[0] == kind


def scrolls(item: QQuickItem) -> bool:
    """Whether something is a ``Scroll``, or made from one as the list of the cast is."""
    known = item.metaObject()
    while known:
        if known.className().split("_QML")[0] == "Scroll":
            return True
        known = known.superClass()
    return False


class SampledWindow:
    """A window, its service, and a hand to steer both."""

    def __init__(
        self,
        home: Path,
        *,
        state: str = "shelf",
        pace_s: float = 0.02,
        has_tray: bool = False,
        key_store: bool = True,
        **preferences: object,
    ) -> None:
        self.home = home
        self.state = state
        self.has_tray = has_tray
        self.drawer = Drawer() if key_store else None
        self._closed = False
        self.app = make_application(["recitara-window"])
        if state != "empty" and not (home / "projects").exists():
            build_shelf(home, damaged=state == "damaged", true_sizes=True)
        slow = state in {"recording", "reading"}
        self.served = self._serve(0.5 if slow else pace_s)
        self.preferences = PreferenceStore(home / "window.json")
        self.preferences.change(**{"motion": "reduced", **preferences})
        self.recitara = RecitaraWindow(
            self.app,
            self.preferences,
            connector=lambda: Client(self.served.line(), renew=lambda start: self.served.line()),
            has_tray=lambda: self.has_tray,
        )
        self.recitara.start()
        _open.append(self)

    def _serve(self, pace_s: float) -> Served:
        studio = Studio(
            ProjectStore(self.home / "projects"),
            ConfigStore(self.home / "config.json", environ={}, find_vault=lambda _: self.drawer),
            sample_tools(pace_s, new=self.state == "new"),
        )
        return Served(studio, JobRunner(self.home / "jobs.json", wait_s=10), idle_s=1e9)

    @property
    def window(self) -> QQuickWindow:
        return self.recitara.window

    @property
    def hub(self):
        return self.recitara.hub

    def show(self, page: str, book: str = "", part: str = "", detail: str = "") -> None:
        """Open a page and wait until everything on it is there."""
        library = self.recitara.bridge.library_bridge
        wait_until(lambda: library.ready, "the shelf")
        for gallery in self.items("GalleryPage"):  # It lies on top of everything.
            gallery.setParentItem(None)
            gallery.deleteLater()
        if page in {"library", "new", "settings"}:
            self.hub.navigation.go(Place(page, part=part))
        elif page == "gallery":
            from recitara.desktop.gallery import show_in

            show_in(self.window, self.recitara.engine)
        else:
            ids = [self.recitara.bridge.library.current["book"]]
            ids += [row["book"] for row in library.others.rows]
            found = next(one for one in ids if one.startswith(book))
            self.hub.navigation.go(Place("book", found, page, part, detail))
            frame = self.recitara.bridge.book
            wait_until(lambda: frame.ready, "the book")
            wait_until(lambda: getattr(frame, page).ready, f"the page {page}")
        if self.state in {"recording", "reading"}:
            self._work(book or "the-canterville-ghost")
        if self.state == "lost":
            self.hub.link._set(LinkState.LOST, "It stopped.")
        self.settle()

    def _work(self, book: str) -> None:
        kind = JobKind.RENDER if self.state == "recording" else JobKind.ANALYSE
        client = self.served.client
        start = client.render if kind is JobKind.RENDER else client.analyse
        start(next(p.id for p in client.projects() if p.id.startswith(book)))
        wait_until(lambda: any(j.done > 2 for j in self.hub.jobs.active), "work to begin")

    def settle(self, seconds: float = _REST_S) -> None:
        """Let everything come to rest: answers arrive, and what depends on them moves."""
        rested = 0.0
        while rested < seconds:
            before = time.monotonic()
            QCoreApplication.processEvents()
            time.sleep(0.002)
            # A computer that was away for a while has not given the window time to rest.
            rested = 0.0 if self.hub.link.busy else rested + min(time.monotonic() - before, 0.01)

    def report(self) -> str:
        """Say how things are, for a test that waits in vain."""
        link, here = self.hub.link, self.hub.navigation.place
        frame = self.recitara.bridge.book
        troubles = [self.recitara.bridge.library_bridge.problem, frame.problem if frame else ""]
        lines = [
            f"The window is at {here}.",
            f"Its link is {link.state} {link.problem}, {len(link._waiting)} questions wait and "
            f"{link._flying} are on their way.",
            *(f"It could not read something: {trouble}" for trouble in troubles if trouble),
            "It shows:",
            *(f"  {line}" for line in self.words().splitlines()[:40]),
            self.served.doing(),
        ]
        return "\n".join(lines)

    def items(
        self, kind: str = "", *, inside: QQuickItem | None = None, **properties: object
    ) -> list[QQuickItem]:
        """Find what is on the page: by the name of its QML type, and by its properties."""

        def walk(item: QQuickItem):
            for child in item.childItems():
                if child.isVisible():
                    yield child
                    yield from walk(child)

        def fits(item: QQuickItem) -> bool:
            return (not kind or is_kind(item, kind)) and all(
                item.property(key) == value for key, value in properties.items()
            )

        return [item for item in walk(inside or self.window.contentItem()) if fits(item)]

    def item(self, kind: str = "", **properties: object) -> QQuickItem:
        """Wait for exactly one thing on the page."""
        found = wait_until(lambda: self.items(kind, **properties), f"{kind} {properties}")
        assert len(found) == 1, f"{len(found)} of {kind} {properties}"
        return found[0]

    def option(self, words: str) -> QQuickItem:
        """One of the possibilities of a ``Choice``."""

        def named(item: QQuickItem) -> bool:
            spoken = QAccessible.queryAccessibleInterface(item)
            return spoken is not None and spoken.text(QAccessible.Text.Name) == words

        (found,) = (item for item in self.items("Option") if named(item))
        return found

    # ---- a hand on the mouse and the keyboard ----

    def click(self, item: QQuickItem, button: Qt.MouseButton = Qt.MouseButton.LeftButton) -> None:
        """Click on something, after scrolling to it as a person would."""
        # On a slow computer things may not have found their place yet. Drawing sees to that.
        self.window.grabWindow()
        around = item.parentItem()
        while around and not scrolls(around):
            around = around.parentItem()
        if around:
            QMetaObject.invokeMethod(around, "reveal", Q_ARG("QQuickItem*", item))
            self.settle()
        middle = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(self.window, button, Qt.KeyboardModifier.NoModifier, middle)
        self.settle()

    def press(self, key: Qt.Key, modifier=Qt.KeyboardModifier.NoModifier) -> None:
        QTest.keyClick(self.window, key, modifier)
        self.settle()

    def type(self, text: str) -> None:
        for letter in text:
            QTest.keyClick(self.window, letter)
        self.settle()

    def words(self) -> str:
        """Everything that can be read on the page."""
        # The page of a book has a `text`, too, which is not a string.
        texts = (item.property("text") for item in self.items() if not is_kind(item, "Prose"))
        return "\n".join(text for text in texts if isinstance(text, str) and text)

    def scroll(self, distance: float) -> None:
        for flickable in self.items():
            if scrolls(flickable):
                most = flickable.property("contentHeight") - flickable.height()
                if most > 0:
                    flickable.setProperty("contentY", min(distance, most))
                    return

    def picture(self, target: Path) -> None:
        image = self.window.grabWindow()
        assert not image.isNull(), "the window could not be drawn"
        assert image.save(str(target))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        _open.remove(self)
        self.recitara.close()
        self.served.stop()
        self.recitara.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
