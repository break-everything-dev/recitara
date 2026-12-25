"""Hearing an engine say words of one's own, how quick it was, and keeping the recording."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QStandardPaths, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.services import EngineEntry
from recitara.contract.wording.trying import how_fast
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.folders import open_folder
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.loudspeaker import Loudspeaker, Track
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.domain.engine import EngineTier
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

SAMPLE = "Once upon a time there was a book that wanted to be heard. This is how it could sound."
"""What an engine says when somebody wants to hear it. It speaks for no author."""
MAX_LENGTH = 600
"""As much as the service takes for a try."""


@QmlElement
@QmlUncreatable("The list of engines has one.")
class EngineTrial(Bridge):
    """One engine at a time, and the last thing it said."""

    changed = Signal()
    _made = Signal(str, object, float)

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._engine: EngineEntry | None = None
        self._words = SAMPLE
        self._recording = b""
        self._speed = ""
        self._made.connect(self._keep)

    def _named(self, engine: str) -> EngineEntry | None:
        known = self.hub.services.engines.value or []
        return next((e for e in known if e.info.id == engine), None)

    @Slot(str)
    def open(self, engine: str) -> None:
        """Turn to an engine. The words stay, so that several can say the same."""
        self._engine, self._recording, self._speed = self._named(engine), b"", ""
        self._update()

    # ---- what the dialog shows ----

    @Property(str, notify=changed)
    def name(self) -> str:
        """What the engine is called."""
        return self._engine.info.name if self._engine else ""

    @Property(str, notify=changed)
    def note(self) -> str:
        """Where the words go, if they leave this computer."""
        if self._engine is None or self._engine.info.tier is not EngineTier.REMOTE:
            return ""
        return f"The words are sent to {self.name}, which may cost a little."

    @Property(str, notify=changed)
    def words(self) -> str:
        """What it is to say."""
        return self._words

    @Property(str, notify=changed)
    def problem(self) -> str:
        """What is wrong with the words."""
        long = len(self._words.strip()) > MAX_LENGTH
        return f"Only the first {MAX_LENGTH} letters are spoken." if long else ""

    @Property(str, notify=changed)
    def speed(self) -> str:
        """How long it took, once it has spoken."""
        return self._speed

    @Property(bool, notify=changed)
    def spoken(self) -> bool:
        """Whether there is a recording of these words that can be saved."""
        return bool(self._recording)

    @Property(str, notify=changed)
    def track(self) -> str:
        """Id of what the button plays."""
        return f"trial {self._engine.info.id if self._engine else ''} {self._spoken}"

    @Property(Loudspeaker, constant=True)
    def loudspeaker(self) -> QObject:
        """Where it is heard."""
        return self.hub.loudspeaker

    @Property(QUrl, notify=changed)
    def suggested(self) -> QUrl:
        """Where to save it, unless the user knows better."""
        place = QStandardPaths.StandardLocation.MusicLocation
        name = self._engine.info.id if self._engine else "engine"
        return QUrl.fromLocalFile(str(Path(QStandardPaths.writableLocation(place)) / f"{name}.wav"))

    @property
    def _spoken(self) -> str:
        return self._words.strip()[:MAX_LENGTH] or SAMPLE

    # ---- what the user can do ----

    @Slot(str)
    def setWords(self, words: str) -> None:  # noqa: N802
        """Let it say something else. What it said before is gone."""
        if words != self._words:
            self._words, self._recording, self._speed = words, b"", ""
            self.changed.emit()

    @Slot()
    def toggle(self) -> None:
        """Let it speak, or be quiet."""
        if self._engine is None:
            return
        engine, words, track = self._engine.info.id, self._spoken, self.track

        def make(client: Client) -> bytes:
            client.health()  # The service may have to start first, which is not the engine's fault.
            began = time.perf_counter()
            recording = client.try_engine(engine, words)
            self._made.emit(track, recording, time.perf_counter() - began)
            return recording

        self.hub.loudspeaker.toggle(Track(track, make))

    @Slot(str, object, float)
    def _keep(self, track: str, recording: bytes, took_s: float) -> None:
        if track == self.track:
            self._recording, self._speed = recording, how_fast(recording, took_s)
            self.changed.emit()

    @Slot(QUrl)
    def save(self, address: QUrl) -> None:
        """Write the recording to a file."""
        file, recording = Path(address.toLocalFile()), self._recording
        if not recording:
            return
        if file.suffix.lower() != ".wav":
            file = file.with_name(f"{file.name}.wav")

        def write(_: Client) -> None:
            try:
                file.write_bytes(recording)
            except OSError as error:
                reason = error.strerror or type(error).__name__
                raise RecitaraError(f"{file} could not be written: {reason}.") from error

        def done(_: None) -> None:
            self.hub.notices.tell(
                f"Saved as {file.name}.",
                "Show the folder",
                lambda: open_folder(self.hub.notices, str(file.parent), "The folder is gone."),
            )

        self._do("save", write, done)
