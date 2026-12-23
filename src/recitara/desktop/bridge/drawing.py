"""Paints icons and other drawings where there is no graphics driver. ``Drawing.qml`` says why."""

import json
from math import ceil
from typing import Any
from xml.sax.saxutils import quoteattr

from PySide6.QtCore import QRectF, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer


class Drawings(QQuickImageProvider):
    """Hands drawings to Qt, as ``image://drawing/…`` with everything about them in the address.

    Qt keeps what it has been given, so an icon is painted once for all places where it stands.
    """

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, name: str, size: QSize, _: QSize) -> QImage:  # noqa: N802
        """Return a drawing by its description."""
        picture = paint(json.loads(QUrl.fromPercentEncoding(name.encode())))
        size.setWidth(picture.width())
        size.setHeight(picture.height())
        return picture


def paint(drawing: dict[str, Any]) -> QImage:
    """Paint what a ``Drawing`` describes, with as many points as the screen has there."""
    width, height, unit = drawing["width"], drawing["height"], drawing["unit"]
    ratio, thickness = drawing["ratio"], drawing["thickness"]
    ends = ("round", "round") if drawing["rounded"] else ("butt", "miter")
    looks = {
        "d": drawing["path"],
        **_colour("fill", drawing["fill"]),
        **_colour("stroke", drawing["stroke"]),
        "stroke-width": thickness,
        "stroke-linecap": ends[0],
        "stroke-linejoin": ends[1],
        "stroke-dasharray": " ".join(str(d * thickness) for d in drawing["dashes"]) or "none",
    }
    path = " ".join(f"{name}={quoteattr(str(value))}" for name, value in looks.items())
    view = f"0 0 {width / unit} {height / unit}"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}"><path {path}/></svg>'
    picture = QImage(
        ceil(width * ratio), ceil(height * ratio), QImage.Format.Format_ARGB32_Premultiplied
    )
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    QSvgRenderer(svg.encode()).render(painter, QRectF(0, 0, width * ratio, height * ratio))
    painter.end()
    return picture


def _colour(what: str, name: str) -> dict[str, object]:
    """Say a colour the way SVG does, which knows nothing of transparent ones."""
    colour = QColor(name)
    return {what: colour.name(), f"{what}-opacity": colour.alphaF()}
