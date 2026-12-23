"""How much room words of the interface will take, before QML has made them."""

from functools import cache, lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF

UI_FAMILY, TITLE_FAMILY = "Recitara Sans", "Recitara Title"
_ENDLESS = 1e6


@cache
def _metrics(family: str, letters: int, weight: QFont.Weight) -> QFontMetricsF:
    font = QFont(family)
    font.setPixelSize(letters)
    font.setWeight(weight)
    return QFontMetricsF(font)


@lru_cache(4096)
def lines_needed(
    text: str,
    width: float,
    letters: int = 14,
    *,
    weight: QFont.Weight = QFont.Weight.Normal,
    family: str = UI_FAMILY,
) -> int:
    """Return how many lines a text takes in a column."""
    if not text:
        return 0
    metrics = _metrics(family, letters, weight)
    room = QRectF(0, 0, max(1, width), _ENDLESS)
    wrap = Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere
    height = metrics.boundingRect(room, int(wrap), text).height()
    return max(1, round(height / metrics.lineSpacing()))
