"""Our icon: for the window, for menus, and with progress for the system tray."""

from functools import cache
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_FILE = Path(__file__).parent / "icons" / "recitara.svg"
SIZES = (16, 22, 24, 32, 44, 48, 64, 128, 256)
_TRAY_SIZES = (16, 22, 24, 32, 44, 48, 64)

_GO, _WAIT, _TRACK = QColor("#2fae7a"), QColor("#f0a030"), QColor("#c8cede")


def drawn(size: int, share: float | None = None, *, waits: bool = False) -> QPixmap:
    """Draw the icon, with a bar for how far the work has come."""
    picture = QPixmap(size, size)
    picture.fill(Qt.GlobalColor.transparent)
    with QPainter(picture) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bar = 0 if share is None else max(3, round(size * 0.16))
        gap = 0 if share is None else max(1, size // 24)
        above = size - bar - gap
        QSvgRenderer(str(ICON_FILE)).render(painter, QRectF((size - above) / 2, 0, above, above))
        if share is not None:
            top = size - bar
            painter.fillRect(QRectF(0, top, size, bar), _TRACK)
            # Whole pixels, so that a small icon keeps a sharp edge.
            done = max(1, round(size * share))
            painter.fillRect(QRectF(0, top, done, bar), _WAIT if waits else _GO)
    return picture


@cache
def app_icon() -> QIcon:
    """Return our icon in every size a desktop may ask for."""
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(drawn(size))
    return icon


def tray_icon(share: float | None, *, waits: bool = False) -> QIcon:
    """Return the icon for the tray; ``waits`` colours the bar for work that needs the user."""
    icon = QIcon()
    for size in _TRAY_SIZES:
        icon.addPixmap(drawn(size, share, waits=waits))
    return icon
