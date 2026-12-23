"""Collects Python's garbage in the window's own thread, and nowhere else.

Python looks for unreachable cycles whenever enough objects have been made, in whatever thread
that happens. A bridge that is part of such a cycle would then be destroyed in a worker, and Qt
crashes if an object of the window dies outside of the window's thread.
"""

import gc

from PySide6.QtCore import QObject, QTimer

_LOOK_MS = 1000


class Collector(QObject):
    """Takes over from Python for as long as it lives."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._was_on = gc.isenabled()
        gc.disable()
        self._timer = QTimer(self, interval=_LOOK_MS)
        self._timer.timeout.connect(self.look)
        self._timer.start()

    def look(self) -> None:
        """Collect what Python would have collected by now."""
        counts, limits = gc.get_count(), gc.get_threshold()
        for generation in (2, 1, 0):
            if limits[generation] and counts[generation] > limits[generation]:
                gc.collect(generation)
                return

    def close(self) -> None:
        """Collect everything once more, and leave the rest to Python again."""
        self._timer.stop()
        gc.collect()
        if self._was_on:
            gc.enable()
