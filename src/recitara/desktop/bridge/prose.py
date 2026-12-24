"""A chapter as a page of a book, for QML: what is in view, and what the mouse does there.

``Prose.qml`` shows it. The Script page and the player both use it, each with marks of its own.
"""

from collections.abc import Callable, Mapping
from itertools import count
from typing import Any
from weakref import WeakValueDictionary

from PySide6.QtCore import QObject, QRectF, QSize, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import QQuickImageProvider

from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.prose import TextRange
from recitara.desktop.model.sounds import words_of
from recitara.desktop.model.voice_colour import VoiceColours
from recitara.desktop.press.layout import SetChapter
from recitara.desktop.press.page import PrintedPage
from recitara.desktop.press.painter import MARGIN, Pen
from recitara.domain.book import Chapter
from recitara.domain.script import ChapterScript, Segment

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_AHEAD = 300
"""So much above and below the window is painted before anybody sees it."""
_WELL_IN_VIEW = 33
"""A line of print of which only the feet can be seen does not count as the first one."""

_numbers = count(1)
_texts: "WeakValueDictionary[int, ProseText]" = WeakValueDictionary()


class Pictures(QQuickImageProvider):
    """Hands the strips to Qt, as ``image://prose/PAGE/STRIP/VERSION``.

    Qt asks in the window's own thread. A painted item would be asked in the thread that draws,
    where waiting for Python can bring the whole window to a halt.
    """

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, name: str, size: QSize, _: QSize) -> QImage:  # noqa: N802
        """Return a picture by its name."""
        text, strip, *_rest = name.split("/")
        found = _texts.get(int(text))
        picture = found.picture(int(strip)) if found else QImage()
        size.setWidth(picture.width())
        size.setHeight(picture.height())
        return picture


@QmlElement
@QmlUncreatable("The bridge of a page makes it.")
class ProseText(QObject):
    """One chapter, set in type. All places are those of ``Chapter.text``."""

    changed = Signal()
    laid = Signal()
    """Every line may have moved: there is another chapter, or the column has another width."""
    selected = Signal()
    shifted = Signal(float)
    """The words at the top of the view have moved down by this much: scroll after them."""

    def __init__(self, appearance: Appearance, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._appearance = appearance
        self._number = next(_numbers)
        _texts[self._number] = self
        self._printed: PrintedPage | None = None
        self._pens: VoiceColours = {}
        self._width, self._ratio = 0, 1.0
        self._view, self._shown = (0.0, 0.0), range(0)
        self._current, self._framing = "", True
        self._anchor: int | None = None
        self._strips = Rows(("strip", "at", "tall", "picture"), key="strip", parent=self)
        self._lines = Rows(
            ("line", "from_", "at", "wide", "tall", "words", "about", "current"),
            key="line",
            parent=self,
        )
        appearance.changed.connect(self._appear)

    # ---- for the bridge of a page ----

    def show(
        self,
        chapter: Chapter,
        script: ChapterScript,
        pens: VoiceColours,
        describe: Callable[[Segment], str],
    ) -> None:
        """Show a chapter, or the same one with other lines.

        ``describe`` says who speaks a line, and whatever else its looks tell, for the ear.
        """
        another = self._printed is None or self._printed.chapter != chapter
        if self._printed is None or another:
            self._printed, self._anchor = PrintedPage(chapter), None
            self._printed.fit(self._width, self._ratio, self._appearance.textScale)
        self._pens = pens
        self._printed.write(script, describe)
        self._printed.mark(current=self._frame_place())
        self._dress()
        if another:
            self.changed.emit()
            self.laid.emit()
            self.selected.emit()

    def hear(self, words: TextRange | None) -> None:
        """Light up the words that are being spoken.

        This paints one or two strips and leaves everything else alone.
        """
        self._mark(heard=words)

    @property
    def page(self) -> SetChapter | None:
        """Where every letter stands, once there is a chapter and a column for it."""
        return self._printed.set if self._printed else None

    @property
    def selection(self) -> TextRange | None:
        """What the user has marked."""
        return self._printed.look.selected if self._printed else None

    def box(self, line: str) -> QRectF:
        """Return the room a line of the script takes on the page."""
        return self._printed.box(line) if self._printed else QRectF()

    # ---- the current line ----

    @Property(str, notify=changed)
    def current(self) -> str:
        """Id of the current line, or nothing."""
        return self._current

    @Slot(str)
    def mark(self, line: str) -> None:
        """Make a line the current one; an empty id leaves none."""
        if line != self._current:
            self._current = line
            self._mark(current=self._frame_place())
            self.changed.emit()

    @Slot(bool)
    def frame(self, visible: bool) -> None:
        """Draw a frame around the current line, or do without for a while."""
        if visible != self._framing:
            self._framing = visible
            self._mark(current=self._frame_place())

    def _frame_place(self) -> TextRange | None:
        shown = self._printed is not None and self._framing
        return self._printed.range_of(self._current) if self._printed and shown else None

    @Slot(str, int, result=str)
    def neighbour(self, line: str, by: int) -> str:
        """Return the id of a line further down, or up; nothing beyond the ends.

        If there is no such line, that is the first one in view.
        """
        if self._printed is None or self.page is None:
            return ""
        if self._printed.segment(line):
            return self._printed.neighbour(line, by)
        y = max(0, self._view[0]) + _WELL_IN_VIEW
        return self.lineOf(self.page.offset_at(0, y))

    # ---- the page ----

    @Slot(int, float)
    def fit(self, width: int, ratio: float) -> None:
        """Set the text in a column of this width, for a screen with ``ratio`` dots to a pixel."""
        self._width, self._ratio = width, ratio
        before, top = self.page, self._view[0]
        if not self._printed or not self._printed.fit(width, ratio, self._appearance.textScale):
            return
        self._refresh()
        self.changed.emit()
        if self.page is not before:
            self.laid.emit()
        if before and self.page and self.page is not before and top > 0:
            offset = before.offset_at(0, top)
            self.shifted.emit(float(self.page.top_of(offset) - before.top_of(offset)))

    def _appear(self) -> None:
        """Follow the user's choice of colours, and of how large letters are."""
        self._dress()
        self.fit(self._width, self._ratio)

    def _dress(self) -> None:
        """Work out how everything looks: after a change of the script, or of the colours."""
        if self._printed is None:
            return
        by_hue = self._appearance.voices
        pens = {
            speaker: Pen(by_hue[str(pen.hue)]["tint"], by_hue[str(pen.hue)]["edge"], pen.underline)
            for speaker, pen in self._pens.items()
        }
        self._printed.dress(self._appearance.colours, pens)
        self._refresh()

    @Property(float, notify=changed)
    def height(self) -> float:
        """How long the page is."""
        return float(self.page.height) if self.page else 0.0

    @Property(int, constant=True)
    def margin(self) -> int:
        """How far the pictures go beyond the column on either side."""
        return MARGIN

    @Property(float, notify=changed)
    def pictureWidth(self) -> float:  # noqa: N802
        """How wide the pictures are."""
        return self._printed.picture_width if self._printed else 0.0

    @Property(QObject, constant=True)
    def strips(self) -> QObject:
        """The parts of the page that are in view, as pictures."""
        return self._strips

    @Property(QObject, constant=True)
    def lines(self) -> QObject:
        """The lines of the script that are in view, for the keyboard and for screen readers."""
        return self._lines

    @Slot(float, float)
    def look(self, top: float, height: float) -> None:
        """Say what part of the page can be seen."""
        self._view = (top, height)
        if self._in_view() != self._shown:
            self._refresh()

    def _in_view(self) -> range:
        top, height = self._view
        if self._printed is None or not height:
            return range(0)
        return self._printed.strips(top - _AHEAD, top + height + _AHEAD)

    def _refresh(self) -> None:
        if self._printed is None:
            return
        self._shown = self._in_view()
        rows = []
        for strip in self._shown:
            top, height = self._printed.place(strip)
            name = f"image://prose/{self._number}/{strip}/{self._printed.version(strip)}"
            rows.append({"strip": strip, "at": top, "tall": height, "picture": name})
        self._strips.show(rows)
        self._lines.show(self._printed.lines(self._shown, self._current))

    def picture(self, strip: int) -> QImage:
        """Paint a strip."""
        return self._printed.picture(strip) if self._printed else QImage()

    def _mark(self, **marks: TextRange | None) -> None:
        if self._printed:
            self._printed.mark(**marks)
            self._refresh()

    # ---- places ----

    @Slot(int, result=QRectF)
    def placeOf(self, offset: int) -> QRectF:  # noqa: N802
        """Return where the line of print stands that has a place of the text: ``y``, ``height``."""
        if self.page is None:
            return QRectF()
        top, height = self.page.row_of(offset)
        return QRectF(0, top, self.page.width, height)

    @Slot(float, float, result=int)
    def offsetAt(self, x: float, y: float) -> int:  # noqa: N802
        """Return the place in the text at a point, or -1 beside the words."""
        offset = self.page.words_at(x, y) if self.page else None
        return -1 if offset is None else offset

    @Slot(int, result=str)
    def lineOf(self, offset: int) -> str:  # noqa: N802
        """Return the id of the line that has a place of the text; nothing for -1."""
        return self._printed.line_of(offset) if self._printed and offset >= 0 else ""

    @Slot(str, result=int)
    def startOf(self, line: str) -> int:  # noqa: N802
        """Return where a line begins in the text, or -1 if there is no such line."""
        segment = self._printed.segment(line) if self._printed else None
        return segment.start if segment else -1

    # ---- the mouse ----

    @Slot(str)
    def point(self, line: str) -> None:
        """Show which line a click would mean."""
        self._mark(pointed=self._printed.range_of(line) if self._printed else None)

    @Slot(float, float)
    def press(self, x: float, y: float) -> None:
        """Begin to mark words."""
        self.clear()
        self._anchor = self.page.offset_at(x, y) if self.page else None

    @Slot(float, float)
    def drag(self, x: float, y: float) -> None:
        """Mark everything between the beginning and here."""
        if self.page and self._anchor is not None:
            here = self.page.offset_at(x, y)
            self._select(TextRange(min(here, self._anchor), max(here, self._anchor)))

    @Slot(float, float)
    def markWord(self, x: float, y: float) -> None:  # noqa: N802
        """Mark the word at a point."""
        offset = self.offsetAt(x, y)
        if self.page and offset >= 0:
            words = words_of(self.page.chapter.text, self.page.paragraph_at(offset))
            self._select(next((w for w in words if w.start <= offset < w.end), None))

    @Slot(float, float)
    def markParagraph(self, x: float, y: float) -> None:  # noqa: N802
        """Mark the whole paragraph at a point."""
        offset = self.offsetAt(x, y)
        if self.page and offset >= 0:
            self._select(self.page.paragraph_at(offset))

    def _select(self, words: TextRange | None) -> None:
        words = words if words and words.end > words.start else None
        if words != self.selection:
            self._mark(selected=words)
            self.selected.emit()

    @Slot()
    def clear(self) -> None:
        """Mark nothing any more."""
        self._select(None)

    @Property(bool, notify=selected)
    def marked(self) -> bool:
        """Whether any words are marked."""
        return self.selection is not None

    @Property("QVariantMap", notify=selected)
    def markedEnd(self) -> Mapping[str, float]:  # noqa: N802
        """Where the marked words end, as ``x`` and ``y``: a good place for a button."""
        pieces: list[Any] = []
        if self.selection and self.page:
            pieces = list(self.page.stretches(*self.selection))
        return {"x": pieces[-1].right, "y": pieces[-1].bottom} if pieces else {"x": 0.0, "y": 0.0}

    @Slot(result=bool)
    def copy(self) -> bool:
        """Copy the marked words, or the current line: as they are in the file."""
        if self._printed is None:
            return False
        words = self.selection or self._printed.range_of(self._current)
        if words:
            QGuiApplication.clipboard().setText(self._printed.chapter.slice(*words))
        return words is not None
