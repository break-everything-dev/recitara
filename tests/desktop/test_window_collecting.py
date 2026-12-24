"""Objects of the window die in the window's thread."""

import gc
import threading

from PySide6.QtCore import QObject, Qt

from recitara.desktop.collecting import Collector


def test_a_bridge_nobody_can_reach_is_not_destroyed_by_a_worker(app) -> None:
    died_in: list[str] = []

    class Cycle(QObject):
        def __init__(self) -> None:
            super().__init__()
            self.itself = self
            thread = threading.current_thread
            self.destroyed.connect(
                lambda: died_in.append(thread().name), Qt.ConnectionType.DirectConnection
            )

    collector = Collector()
    Cycle()
    # Far more than Python needs to see before it starts collecting by itself.
    worker = threading.Thread(target=lambda: [[] for _ in range(200_000)], name="worker")
    worker.start()
    worker.join()
    assert not died_in
    collector.close()
    assert died_in == [threading.main_thread().name]
    assert gc.isenabled()
