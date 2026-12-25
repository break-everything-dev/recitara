"""Paints a part of a page: highlighter pens below the letters, and marks around them."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from recitara.contract.editing.lines import TextRange
from recitara.desktop.press.layout import SetChapter, SetParagraph, Stretch
from recitara.domain.book import ParagraphKind


@dataclass(frozen=True)
class Pen:
    """The highlighter pen of a voice."""

    tint: QColor
    edge: QColor
    underline: str
    """``solid``, ``dashed``, ``dotted`` or ``double``: tells voices apart that share a hue."""


@dataclass(frozen=True)
class Line:
    """How a line of the script looks."""

    start: int
    end: int
    pen: Pen | None = None
    unsure: bool = False


@dataclass(frozen=True)
class Look:
    """Everything that is drawn besides the letters."""

    colours: Mapping[str, QColor]
    lines: Mapping[int, Sequence[Line]] = field(default_factory=dict)
    """By paragraph, so that a strip need not look at all of them."""
    sounds: Sequence[TextRange] = ()
    current: TextRange | None = None
    """The line that is open or was chosen last: with a frame around it."""
    pointed: TextRange | None = None
    """The line under the mouse."""
    heard: TextRange | None = None
    """The words that are being spoken."""
    selected: TextRange | None = None
    """The words the user has marked."""


MARGIN = 8
"""Strokes and frames go beyond the column by a little, so pictures are wider on both sides."""
_NEAR = 40
"""Lines this close to a strip may reach into it with a stroke or a frame."""
# In parts of the height of the letters:
_REACH = 0.14
"""How far the stroke of a pen goes beyond the words."""
_UNDER = 0.34
"""Distance of an underline from the baseline."""


def paint(chapter: SetChapter, look: Look, top: float, height: float, ratio: float) -> QImage:
    """Return a strip of the page as a picture, with ``ratio`` dots to a pixel."""
    size = QSizeF(chapter.width + 2 * MARGIN, height) * ratio
    picture = QImage(size.toSize(), QImage.Format.Format_RGB32)
    picture.setDevicePixelRatio(ratio)
    picture.fill(look.colours["page"])
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(MARGIN, -top)
    clip = QRectF(-MARGIN, top, chapter.width + 2 * MARGIN, height)
    for paragraph in chapter.between(top - _NEAR, top + height + _NEAR):
        if paragraph.paragraph.kind is ParagraphKind.BREAK:
            _paint_break(painter, chapter, paragraph, look)
        else:
            _paint_paragraph(painter, paragraph, look, clip)
    painter.end()
    return picture


def _paint_break(
    painter: QPainter, chapter: SetChapter, paragraph: SetParagraph, look: Look
) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(look.colours["edge"])
    middle = chapter.width / 2
    for step in range(-4, 5):
        painter.drawEllipse(QPointF(middle + step * 9, paragraph.top + 2.5), 2, 2)


def _paint_paragraph(painter: QPainter, paragraph: SetParagraph, look: Look, clip: QRectF) -> None:
    def seen(where: TextRange | Line | None) -> Iterable[Stretch]:
        if where is None or where.start >= paragraph.paragraph.end:
            return ()
        if where.end <= paragraph.paragraph.start:
            return ()
        end = min(where.end, paragraph.paragraph.end)
        found = paragraph.stretches(where.start, end)
        return (s for s in found if s.bottom + _NEAR > clip.top() and s.top < clip.bottom())

    colours, lines = look.colours, look.lines.get(paragraph.paragraph.index, ())
    for line in lines:
        if line.pen:
            for piece in seen(line):
                painter.fillRect(_stroke(piece), line.pen.tint)
    for piece in seen(look.pointed):
        painter.fillRect(_stroke(piece), colours["veil"])
    # With an edge: on some pens the light alone could hardly be seen.
    painter.setPen(QPen(colours["go"], 1))
    painter.setBrush(colours["heard"])
    for piece in seen(look.heard):
        painter.drawRoundedRect(_stroke(piece).adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)
    for piece in seen(look.selected):
        painter.fillRect(_block(piece), colours["selection"])
    for line in lines:
        for piece in seen(line) if line.pen or line.unsure else ():
            if line.unsure:
                _underline(painter, piece, colours["wait"], "solid", 3)
            elif line.pen:
                _underline(painter, piece, line.pen.edge, line.pen.underline, 2)
    for sound in look.sounds:
        for piece in seen(sound):
            _wave(painter, piece, colours["mark"])
    painter.setPen(colours["ink"])
    painter.setBrush(Qt.BrushStyle.NoBrush)
    paragraph.layout.draw(painter, QPointF(paragraph.left, paragraph.top), (), clip)
    frame = QPainterPath()
    for piece in seen(look.current):
        around = QPainterPath()
        # A little higher than its line, or the edge between two would stay.
        around.addRect(piece.left - 4, piece.row, piece.right - piece.left + 8, piece.step + 0.5)
        frame = frame.united(around)
    # One frame around all of the line, not one for each line of print.
    pen = QPen(colours["focus"], 2)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPath(frame)


def _block(piece: Stretch) -> QRectF:
    """The room the letters take."""
    return QRectF(piece.left, piece.top, piece.right - piece.left, piece.bottom - piece.top)


def _stroke(piece: Stretch) -> QRectF:
    """A stroke of a pen: a little lower than the letters, so that strokes never touch."""
    height, reach = piece.ascent + piece.descent, _REACH * piece.letters
    return QRectF(
        piece.left - reach,
        round(piece.top + 0.14 * height),
        piece.right - piece.left + 2 * reach,
        round(0.78 * height),
    )


def _underline(painter: QPainter, piece: Stretch, colour: QColor, kind: str, thick: float) -> None:
    y = round(piece.baseline + _UNDER * piece.letters) + thick / 2
    pen = QPen(colour, thick)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    if kind == "dashed":
        pen.setDashPattern([3, 1.5])
    elif kind == "dotted":
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setDashPattern([0.01, 2])
    painter.setPen(pen)
    if kind == "double":
        pen.setWidthF(1)
        painter.setPen(pen)
        for shift in (-0.5, 2.5):
            painter.drawLine(QPointF(piece.left, y + shift), QPointF(piece.right, y + shift))
        return
    painter.drawLine(QPointF(piece.left, y), QPointF(piece.right, y))


_WAVE = 3.5
"""Half the length of a wave."""


def _wave(painter: QPainter, piece: Stretch, colour: QColor) -> None:
    """Draw a wave under words that can be heard as a sound."""
    x, y, up = piece.left, piece.baseline + 0.3 * piece.letters + 2, True
    path = QPainterPath(QPointF(x, y))
    while x < piece.right:
        path.quadTo(QPointF(x + _WAVE / 2, y + (-3 if up else 3)), QPointF(x + _WAVE, y))
        x, up = x + _WAVE, not up
    painter.save()
    painter.setClipRect(
        QRectF(piece.left, y - 4, piece.right - piece.left, 8), Qt.ClipOperation.IntersectClip
    )
    painter.setPen(QPen(colour, 1.5))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.restore()
