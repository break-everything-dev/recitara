"""Where every letter of a chapter stands on the page.

Places in the text are always those of ``Chapter.text``. That the page shows curly quotes and
real dashes is known here and nowhere else.
"""

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import NamedTuple, cast

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetricsF, QTextCharFormat, QTextLayout, QTextLine, QTextOption

from recitara.contract.editing.lines import TextRange
from recitara.desktop.model.typeset import Dressed, dress
from recitara.domain.book import Chapter, Paragraph, ParagraphKind

BOOK_FAMILY, TITLE_FAMILY = "Recitara Book", "Recitara Title"
_NEW_LINE = "\u2028"
"""How Qt wants to be told that a line ends within a paragraph."""
_NEAR = 3
"""This many pixels beside a word still count as on it."""


@dataclass(frozen=True)
class Style:
    """How a kind of paragraph is set. All lengths are pixels."""

    step: int
    """From one line to the next."""
    letters: int = 19
    """Height of the letters."""
    family: str = BOOK_FAMILY
    title: bool = False
    italic: bool = False
    left: int = 0
    right: int = 0
    indent: int = 0
    above: int = 0
    below: int = 0

    def sized(self, scale: float) -> "Style":
        """Return the same with larger or smaller letters, and everything in proportion."""
        lengths = ("step", "letters", "left", "right", "indent", "above", "below")
        return replace(self, **{name: round(getattr(self, name) * scale) for name in lengths})

    def font(self) -> QFont:
        """Return the typeface, with the old-style figures that suit running text."""
        font = QFont(self.family)
        font.setPixelSize(self.letters)
        font.setItalic(self.italic)
        if self.title:
            font.setWeight(QFont.Weight.Bold)
        else:
            font.setFeature(QFont.Tag("onum"), 1)
        return font


STYLES = {
    ParagraphKind.HEADING: Style(
        step=38, letters=30, family=TITLE_FAMILY, title=True, above=36, below=36
    ),
    ParagraphKind.BODY: Style(step=33, indent=30, above=6),
    ParagraphKind.VERSE: Style(step=33, italic=True, left=48, above=23, below=23),
    ParagraphKind.LETTER: Style(step=33, left=30, right=30, above=23, below=23),
    ParagraphKind.BREAK: Style(step=5, above=30, below=30),
}


class Stretch(NamedTuple):
    """Words that stand next to each other in one line of the page."""

    left: float
    right: float
    baseline: float
    ascent: float
    descent: float
    row: float
    """Where the line of print begins that they are in."""
    step: float
    """And how high it is."""
    letters: int
    """Height of the letters."""

    @property
    def top(self) -> float:
        """Where the letters begin."""
        return self.baseline - self.ascent

    @property
    def bottom(self) -> float:
        """Where the letters end."""
        return self.baseline + self.descent


class Row(NamedTuple):
    """One line of the page, by its places in the shown text."""

    first: int
    end: int
    baseline: float


class SetParagraph:
    """A paragraph in its place."""

    def __init__(
        self,
        paragraph: Paragraph,
        chapter: Chapter,
        style: Style,
        *,
        top: int,
        width: int,
        flush: bool,
    ) -> None:
        self.paragraph = paragraph
        self.style = style
        self.top = top
        self.left = style.left
        self.rows: list[Row] = []
        self._source = chapter.slice(paragraph.start, paragraph.end)
        self.dressed: Dressed = dress(self._source)
        self.font = style.font()
        metrics = QFontMetricsF(self.font)
        self.ascent, self.descent = metrics.ascent(), metrics.descent()
        self.layout = QTextLayout(self.dressed.text.replace("\n", _NEW_LINE), self.font)
        if paragraph.kind is ParagraphKind.BREAK:
            self.height = style.step
            return
        self.layout.setCacheEnabled(True)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.layout.setTextOption(option)
        self.layout.setFormats(list(self._italics(chapter)))
        self._break_lines(width - style.left - style.right, 0 if flush else style.indent)
        self.height = style.step * len(self.rows)

    def _italics(self, chapter: Chapter) -> Iterator[QTextLayout.FormatRange]:
        for emphasis in chapter.emphasis:
            start = max(emphasis.start, self.paragraph.start)
            end = min(emphasis.end, self.paragraph.end)
            if start >= end:
                continue
            look = QTextLayout.FormatRange()
            look.start = self.shown(start)
            look.length = self.shown(end) - look.start
            letters = QTextCharFormat()
            # Within italics, print sets a word apart by not slanting it.
            letters.setFontItalic(not self.style.italic)
            look.format = letters
            yield look

    def _break_lines(self, width: int, indent: int) -> None:
        # Leave out the generous line of the font: ours has a fixed height, and the letters
        # stand on whole pixels.
        rise = round((self.style.step + self.ascent - self.descent) / 2)
        self.layout.beginLayout()
        while (line := self.layout.createLine()).isValid():
            before = 0 if self.rows else indent
            line.setLineWidth(width - before)
            baseline = self.style.step * len(self.rows) + rise
            left = (width - line.naturalTextWidth()) / 2 if self.style.title else before
            line.setPosition(QPointF(round(left), baseline - line.ascent()))
            first = line.textStart()
            self.rows.append(Row(first, first + line.textLength(), baseline))
        self.layout.endLayout()

    @property
    def bottom(self) -> int:
        """Where its last line ends."""
        return self.top + self.height

    def shown(self, offset: int) -> int:
        """Return the place in the shown text for one in the chapter."""
        return self.dressed.shown(offset - self.paragraph.start)

    def plain(self, shown: int) -> int:
        """Return the place in the chapter for one in the shown text."""
        return self.paragraph.start + self.dressed.plain(shown)

    def _words_end(self, begin: int, stop: int) -> int:
        """Leave out the blank at the end of a line, which belongs to nobody."""
        while stop > begin and self._source[self.dressed.plain(stop) - 1].isspace():
            stop -= 1
        return stop

    def stretches(self, start: int, end: int) -> Iterator[Stretch]:
        """Return where the words between two places of the chapter stand, line by line."""
        first, last = self.shown(max(start, self.paragraph.start)), self.shown(end)
        for number, row in enumerate(self.rows):
            begin = max(first, row.first)
            stop = self._words_end(begin, min(last, row.end))
            if begin >= stop:
                continue
            line = self.layout.lineAt(number)
            yield Stretch(
                left=self.left + _x(line, begin),
                right=self.left + _x(line, stop),
                baseline=self.top + row.baseline,
                ascent=self.ascent,
                descent=self.descent,
                row=self.top + number * self.style.step,
                step=self.style.step,
                letters=self.style.letters,
            )

    def words_at(self, x: float, y: float) -> int | None:
        """Return the place in the chapter of the letter at a point, or nothing beside them."""
        number = int((y - self.top) // self.style.step)
        if not 0 <= number < len(self.rows):
            return None
        row, line = self.rows[number], self.layout.lineAt(number)
        begin = self.left + _x(line, row.first) - _NEAR
        stop = self.left + _x(line, self._words_end(row.first, row.end)) + _NEAR
        if not begin <= x <= stop:
            return None
        found = line.xToCursor(x - self.left, QTextLine.CursorPosition.CursorOnCharacter)
        return self.plain(min(found, max(row.first, row.end - 1)))

    def offset_at(self, x: float, y: float) -> int:
        """Return the place in the chapter that is nearest to a point next to this paragraph."""
        if not self.rows:
            return self.paragraph.start
        number = max(0, min(int((y - self.top) // self.style.step), len(self.rows) - 1))
        return self.plain(self.layout.lineAt(number).xToCursor(x - self.left))


def _x(line: QTextLine, position: int) -> float:
    # Its type says "object"; it answers with the place it found, too.
    return cast(tuple[float, int], line.cursorToX(position))[0]


class SetChapter:
    """A chapter, set in a column of a certain width. ``scale`` makes the letters larger."""

    def __init__(self, chapter: Chapter, width: int, scale: float = 1.0) -> None:
        self.chapter = chapter
        self.width = width
        self.paragraphs: list[SetParagraph] = []
        styles = {kind: style.sized(scale) for kind, style in STYLES.items()}
        top, gap, before = 0, 0, None
        for paragraph in chapter.paragraphs:
            style = styles[paragraph.kind]
            if self.paragraphs:
                # As in print, the larger of two gaps counts, not both.
                top += max(gap, style.above)
            # The first paragraph after a heading or a break starts flush, as printers do.
            flush = before in {None, ParagraphKind.HEADING, ParagraphKind.BREAK}
            made = SetParagraph(paragraph, chapter, style, top=top, width=width, flush=flush)
            self.paragraphs.append(made)
            top, gap, before = made.bottom, style.below, paragraph.kind
        self.height = top
        self._tops = [p.top for p in self.paragraphs]
        self._starts = [p.paragraph.start for p in self.paragraphs]

    def between(self, top: float, bottom: float) -> list[SetParagraph]:
        """Return the paragraphs that touch a part of the page."""
        first = max(0, bisect_right(self._tops, top) - 1)
        last = bisect_right(self._tops, bottom)
        return [p for p in self.paragraphs[first:last] if p.bottom > top and p.top < bottom]

    def stretches(self, start: int, end: int) -> Iterator[Stretch]:
        """Return where the words between two places stand, line by line."""
        for paragraph in self.paragraphs[max(0, bisect_right(self._starts, start) - 1) :]:
            if paragraph.paragraph.start >= end:
                return
            yield from paragraph.stretches(start, min(end, paragraph.paragraph.end))

    def row_of(self, offset: int) -> tuple[int, int]:
        """Return where the line of print begins that has a place of the text, and its height."""
        if not self.paragraphs:
            return 0, 0
        found = self.paragraphs[max(0, bisect_right(self._starts, offset) - 1)]
        shown = found.shown(min(offset, found.paragraph.end))
        number = max(0, bisect_right([row.first for row in found.rows], shown) - 1)
        return found.top + number * found.style.step, found.style.step

    def top_of(self, offset: int) -> int:
        """Return where the line of print begins that has a place of the text."""
        return self.row_of(offset)[0]

    def offset_at(self, x: float, y: float) -> int:
        """Return the place in the text that is nearest to a point on the page."""
        if not self.paragraphs:
            return 0
        found = self.paragraphs[max(0, bisect_right(self._tops, y) - 1)]
        return found.offset_at(x, y)

    def words_at(self, x: float, y: float) -> int | None:
        """Return the place in the text of the letter at a point, or nothing beside them."""
        found = (paragraph.words_at(x, y) for paragraph in self.between(y, y + 1))
        return next((place for place in found if place is not None), None)

    def paragraph_at(self, offset: int) -> TextRange:
        """Return where the paragraph begins and ends that has a certain place."""
        found = self.paragraphs[max(0, bisect_right(self._starts, offset) - 1)].paragraph
        return TextRange(found.start, found.end)
