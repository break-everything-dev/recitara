"""Where in the window we are, and how we got there."""

from typing import NamedTuple

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.next_step import Section

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_LONGEST_WAY_BACK = 50


class Place(NamedTuple):
    """A page: ``library``, ``new``, ``settings``, or ``book`` with what is open in it."""

    page: str = "library"
    book: str = ""
    section: str = ""
    part: str = ""
    """A chapter by its index, a character by its id, or a group of the settings."""
    detail: str = ""
    """Something on the page: a line of the script by its id or, as ``place_in_text`` writes it,
    by a place in the text; or an attribute of a voice."""


_AT = "at-"


def place_in_text(start: int) -> str:
    """Name a place in a chapter by its offset, for ``Place.detail``."""
    return f"{_AT}{start}"


def offset_of(detail: str) -> int | None:
    """Return the offset ``place_in_text`` was given, or ``None`` for any other detail."""
    start = detail.removeprefix(_AT)
    return int(start) if start != detail and start.isdecimal() else None


@QmlElement
@QmlUncreatable("The window has one.")
class Navigation(QObject):
    """The address bar that the window does not show."""

    changed = Signal()
    leaving = Signal()
    """The place is about to change. What somebody is typing there counts as said."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.place = Place()
        self._before: list[Place] = []

    def go(self, place: Place, *, instead: bool = False) -> None:
        """Open a page. ``instead`` leaves no way back to the one before."""
        if place == self.place:
            return
        self.leaving.emit()
        if not instead:
            self._before = [*self._before, self.place][-_LONGEST_WAY_BACK:]
        self.place = place
        self.changed.emit()

    @Property(str, notify=changed)
    def page(self) -> str:
        """The page, see ``Place``."""
        return self.place.page

    @Property(str, notify=changed)
    def book(self) -> str:
        """Id of the open book."""
        return self.place.book

    @Property(str, notify=changed)
    def section(self) -> str:
        """The open part of the book."""
        return self.place.section

    @Property(str, notify=changed)
    def part(self) -> str:
        """The open chapter or character."""
        return self.place.part

    @Property(str, notify=changed)
    def detail(self) -> str:
        """What to show on the page first."""
        return self.place.detail

    @Property(bool, notify=changed)
    def hasBack(self) -> bool:  # noqa: N802
        """Whether ``back`` leads anywhere."""
        return bool(self._before)

    @Slot()
    def openLibrary(self) -> None:  # noqa: N802
        """Show the shelf."""
        self.go(Place())

    @Slot()
    def openNew(self) -> None:  # noqa: N802
        """Show the page where books come in."""
        self.go(Place("new"))

    @Slot()
    @Slot(str)
    def openSettings(self, group: str = "") -> None:  # noqa: N802
        """Show the settings, for instance the group ``keys``."""
        self.go(Place("settings", part=group))

    @Slot(str)
    @Slot(str, str)
    def openBook(self, book: str, section: str = Section.TEXT) -> None:  # noqa: N802
        """Open a book at one of its parts."""
        self.go(Place("book", book, section))

    @Slot(str)
    def openSection(self, section: str) -> None:  # noqa: N802
        """Turn to another part of the open book."""
        self.go(Place("book", self.place.book, section))

    @Slot(str, str)
    @Slot(str, str, str)
    def openPart(self, section: str, part: str, detail: str = "") -> None:  # noqa: N802
        """Turn to a chapter or a character of the open book, and there to a detail."""
        self.go(Place("book", self.place.book, section, part, detail))

    @Slot(int, int)
    def openTextAt(self, chapter: int, start: int) -> None:  # noqa: N802
        """Turn to the script where a quotation stands."""
        self.openPart(Section.SCRIPT, str(chapter), place_in_text(start))

    @Slot()
    def back(self) -> None:
        """Return to where we were before."""
        if self._before:
            self.leaving.emit()
            self.place = self._before.pop()
            self.changed.emit()

    def forget(self, book: str) -> None:
        """Leave a book that is gone, and never lead back to it."""
        self._before = [place for place in self._before if place.book != book]
        if self.place.book == book:
            self.go(Place(), instead=True)
