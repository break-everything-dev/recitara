"""A chapter that is set in type and can be printed, strip by strip."""

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import replace
from math import ceil
from typing import Any

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage

from recitara.desktop.model.attribution import needs_check
from recitara.desktop.model.prose import TextRange
from recitara.desktop.model.typeset import typeset
from recitara.desktop.press.layout import SetChapter
from recitara.desktop.press.painter import MARGIN, Line, Look, Pen, paint
from recitara.domain.book import Chapter
from recitara.domain.script import ChapterScript, Segment

_STRIP = 256
"""Height of a strip, roughly. Small enough to be painted between two frames."""


class PrintedPage:
    """The text in its column, the marks on it, and which strips have to be painted anew.

    Every strip has a version. It changes with whatever can be seen on that strip.
    """

    def __init__(self, chapter: Chapter) -> None:
        self.chapter = chapter
        self.set: SetChapter | None = None
        """Where every letter stands; unknown until the width of the column is known."""
        self.look = Look(colours={})
        self.width, self.ratio, self.scale = 0, 1.0, 1.0
        self._script = ChapterScript(chapter=chapter.index, segments=())
        self._segments: dict[str, Segment] = {}
        self._describe: Callable[[Segment], str] = lambda _: ""
        self._rows: dict[str, dict[str, Any]] = {}
        self._edition, self._versions = 0, defaultdict[int, int](int)

    # ---- what is on it ----

    def write(self, script: ChapterScript, describe: Callable[[Segment], str]) -> None:
        """Take another script. ``describe`` says who speaks a line, for the ear."""
        self._script, self._describe = script, describe
        self._segments = {segment.id: segment for segment in script.segments}
        self._rows.clear()

    def dress(self, colours: Mapping[str, QColor], pens: Mapping[str, Pen]) -> None:
        """Give everything its colour. What looks as before is not painted again."""
        lines: dict[int, list[Line]] = defaultdict(list)
        for segment in self._script.segments:
            look = Line(segment.start, segment.end, pens.get(segment.speaker), needs_check(segment))
            lines[segment.paragraph].append(look)
        sounds = tuple(TextRange(cue.at, cue.until) for cue in self._script.cues)
        before = self.look
        self.look = replace(before, colours=colours, lines=lines, sounds=sounds)
        if colours is not before.colours:
            self._edition += 1
            return
        for paragraph in lines.keys() | before.lines.keys():
            was, now = before.lines.get(paragraph, ()), lines.get(paragraph, ())
            for line in (*was, *now):
                if (line in was) != (line in now):
                    self._touch(TextRange(line.start, line.end))
        for sound in set(before.sounds) ^ set(sounds):
            self._touch(sound)

    def fit(self, width: int, ratio: float, scale: float) -> bool:
        """Fit the text into a column; return whether anything has changed.

        ``ratio`` is how many dots of the screen make a pixel, ``scale`` how large letters are.
        """
        if width <= 0 or (width, ratio, scale) == (self.width, self.ratio, self.scale):
            return False
        if (width, scale) != (self.width, self.scale):
            self.set = SetChapter(self.chapter, width, scale)
            self._rows.clear()
        self.width, self.ratio, self.scale = width, ratio, scale
        self._edition += 1
        return True

    def mark(self, **marks: TextRange | None) -> None:
        """Change some of the ranges in ``Look``. Only the strips they touch are painted anew."""
        before, self.look = self.look, replace(self.look, **marks)  # type: ignore[arg-type]
        for name, after in marks.items():
            was = getattr(before, name)
            if was and after and name == "selected":
                # While the mouse moves, only an end of what is marked changes.
                for one, other in ((was.start, after.start), (was.end, after.end)):
                    self._touch(TextRange(min(one, other), max(one, other)))
            elif was != after:
                self._touch(was)
                self._touch(after)

    def _touch(self, where: TextRange | None) -> None:
        if where is None or self.set is None:
            return
        pieces = self.set.stretches(*where)
        touched = {
            int(max(0, y) // self.strip)
            for piece in pieces
            for y in (piece.row - 2, piece.row + piece.step + 2)
        }
        for strip in touched:
            self._versions[strip] += 1

    # ---- its lines ----

    def segment(self, line: str) -> Segment | None:
        """Return a line of the script by its id."""
        return self._segments.get(line)

    def range_of(self, line: str) -> TextRange | None:
        """Return where a line begins and ends in the text."""
        segment = self._segments.get(line)
        return TextRange(segment.start, segment.end) if segment else None

    def line_of(self, offset: int) -> str:
        """Return the id of the line that has a place of the text."""
        segments = self._script.segments
        found = bisect_right(segments, offset, key=lambda s: s.start) - 1
        return segments[found].id if found >= 0 else ""

    def neighbour(self, line: str, by: int) -> str:
        """Return the id of a line further down, or up; nothing beyond the ends."""
        lines = list(self._segments)
        at = lines.index(line) + by
        return lines[at] if 0 <= at < len(lines) else ""

    def box(self, line: str) -> QRectF:
        """Return the room a line takes."""
        where, box = self.range_of(line), QRectF()
        for piece in self.set.stretches(*where) if where and self.set else ():
            width, height = piece.right - piece.left, piece.bottom - piece.top
            box = box.united(QRectF(piece.left, piece.top, width, height))
        return box

    def lines(self, strips: range, current: str) -> list[dict[str, Any]]:
        """Describe the lines on some strips, for the keyboard and for screen readers.

        The current line is always among them: it may have the keyboard.
        """
        if self.set is None or not strips:
            return []
        within = self.set.between(strips.start * self.strip, strips.stop * self.strip)
        seen = {paragraph.paragraph.index for paragraph in within}
        return [
            {**self._line(segment), "current": segment.id == current}
            for segment in self._script.segments
            if segment.paragraph in seen or segment.id == current
        ]

    def _line(self, segment: Segment) -> dict[str, Any]:
        if segment.id not in self._rows:
            box = self.box(segment.id)
            self._rows[segment.id] = {
                "line": segment.id,
                "from_": box.x(),
                "at": box.y(),
                "wide": box.width(),
                "tall": box.height(),
                "words": typeset(self.chapter.slice(segment.start, segment.end)),
                "about": self._describe(segment),
            }
        return self._rows[segment.id]

    # ---- its strips ----

    @property
    def strip(self) -> float:
        """Height of a strip: a whole number of dots, or Qt would have to blur it."""
        return round(_STRIP * self.ratio) / self.ratio

    @property
    def picture_width(self) -> float:
        """Width of a strip, again a whole number of dots."""
        return round((self.width + 2 * MARGIN) * self.ratio) / self.ratio

    def strips(self, top: float, bottom: float) -> range:
        """Return the numbers of the strips between two heights."""
        if self.set is None:
            return range(0)
        last = int((self.set.height + MARGIN - 1) // self.strip)
        return range(max(0, int(top // self.strip)), min(int(bottom // self.strip), last) + 1)

    def place(self, strip: int) -> tuple[float, float]:
        """Return where a strip begins, and its height. The last one ends with the page."""
        top = strip * self.strip
        left = (self.set.height if self.set else 0) + MARGIN - top
        return top, min(self.strip, ceil(left * self.ratio) / self.ratio)

    def version(self, strip: int) -> str:
        """Return what tells the picture of a strip from the one before."""
        return f"{self._edition}.{self._versions[strip]}"

    def picture(self, strip: int) -> QImage:
        """Paint a strip."""
        if self.set is None:
            return QImage()
        return paint(self.set, self.look, *self.place(strip), self.ratio)
