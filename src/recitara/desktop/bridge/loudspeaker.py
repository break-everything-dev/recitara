"""The one loudspeaker of the window. Starting a sound always ends the one before."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.link import Link
from recitara.desktop.bridge.player import Player
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.preferences import PreferenceStore
from recitara.ports import EngineUnavailableError, RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_UNPLAYABLE = "This sound could not be played. {}"
_DEAF = (
    "No sound device was found, so there is nothing to hear. Connect or switch on a loudspeaker "
    "or headphones, and it goes on there."
)
_SAVE_MS = 800


@dataclass(frozen=True)
class Track:
    """Something to hear."""

    id: str
    make: Callable[[Client], Path | bytes]
    """Where the sound is, or the sound itself. Asked for in a worker; it may take a while."""
    title: str = ""
    """Set for sounds that go on for a while: their name in the small player."""
    on_end: Callable[[], None] | None = None
    """What to do when the sound has been heard to its end."""
    book: str = ""
    """Id of the book this is a chapter of."""
    of: str = ""
    """Title of that book."""
    version: str = ""
    """Another one means that there is a newer recording behind the same id."""


@QmlElement
@QmlUncreatable("The window has one.")
class Loudspeaker(QObject):
    """Plays tracks. Pages compare ``track`` with the id of theirs to know what it does."""

    changed = Signal()
    moved = Signal()
    failed = Signal(str)
    voiceless = Signal(str)
    """There is no engine to say it with, or its voices are not here yet; with the reason."""

    def __init__(
        self, link: Link, preferences: PreferenceStore, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._link = link
        self._preferences = preferences
        self._track: Track | None = None
        self._state = "idle"
        self._start = 0.0
        self._file: Path | None = None
        self._muted = False
        self._said_deaf = False
        self._volume = preferences.value.volume
        self._keep_volume = QTimer(self, singleShot=True, interval=_SAVE_MS)
        self._keep_volume.timeout.connect(self._save_volume)
        self._player = Player(self)
        self._player.set_rate(preferences.value.playback_rate)
        self._player.playing.connect(self._began)
        self._player.paused.connect(lambda: self._set("paused"))
        self._player.ended.connect(self._ended)
        self._player.failed.connect(self._broken)
        self._player.moved.connect(self.moved)
        self._player.devices_changed.connect(self.changed)

    # ---- for pages ----

    @Property(str, notify=changed)
    def track(self) -> str:
        """Id of the sound that plays, waits or is on its way."""
        return self._track.id if self._track else ""

    @Property(str, notify=changed)
    def title(self) -> str:
        """Its name, if it is one of those that go on for a while."""
        return self._track.title if self._track else ""

    @Property(str, notify=changed)
    def book(self) -> str:
        """Id of the book it is a chapter of, if it is one."""
        return self._track.book if self._track else ""

    @Property(str, notify=changed)
    def of(self) -> str:
        """Title of that book."""
        return self._track.of if self._track else ""

    @property
    def version(self) -> str:
        """Which recording it is, of those that had the same id."""
        return self._track.version if self._track else ""

    @Property(str, notify=changed)
    def state(self) -> str:
        """``idle``, ``loading``, ``playing`` or ``paused``."""
        return self._state

    @Property(float, notify=moved)
    def position(self) -> float:
        """Seconds since the beginning."""
        if self._track is None:
            return 0.0
        return self._start if self._state == "loading" else self._player.position

    @Property(float, notify=moved)
    def duration(self) -> float:
        """Length in seconds, or 0 while it is not known."""
        known = self._track is not None and self._state != "loading"
        return self._player.duration if known else 0.0

    @Property(float, notify=changed)
    def rate(self) -> float:
        """How fast it plays, 1 being the pace of the recording."""
        return self._preferences.value.playback_rate

    @Property(float, notify=changed)
    def volume(self) -> float:
        """How loud it is, from 0 to 1."""
        return self._volume

    @Property(bool, notify=changed)
    def muted(self) -> bool:
        """Whether it is silent for a moment, without forgetting how loud it was."""
        return self._muted

    @Property(str, notify=changed)
    def warning(self) -> str:
        """Why there is nothing to hear although something plays."""
        return _DEAF if self._player.mute else ""

    @Slot(str, result=str)
    def stateOf(self, track: str) -> str:  # noqa: N802
        """Return the state for the play button of a track."""
        return self._state if self._track and self._track.id == track else "idle"

    def toggle(self, track: Track) -> None:
        """Play a track, or pause it if it is the one playing."""
        if self._track is None or self._track.id != track.id:
            self.play(track)
        else:
            self.playOrPause()

    def play(self, track: Track, start: float = 0.0) -> None:
        """Play a track from ``start`` seconds on."""
        self._release()
        self._track, self._start = track, start
        self._set("loading")

        def ready(sound: Path | bytes) -> None:
            if self._track is track:
                self._player.play(self._as_file(sound), self._start)

        def refused(error: RecitaraError) -> None:
            if self._track is track:
                self.stop()
                missing = isinstance(error, EngineUnavailableError)
                (self.voiceless if missing else self.failed).emit(str(error))

        self._link.ask(track.make, ready, refused)

    @Slot()
    def playOrPause(self) -> None:  # noqa: N802
        """Pause, or play on."""
        if self._state == "playing":
            self._player.pause()
        elif self._state == "paused":
            self._player.resume()
        else:
            self.stop()

    @Slot()
    def stop(self) -> None:
        """Be quiet."""
        self._release()
        self._track = None
        self._set("idle")
        self.moved.emit()

    @Slot(float)
    def seek(self, seconds: float) -> None:
        """Go to a place in the sound."""
        if self._track is None:
            return
        if self._state == "loading":
            self._start = max(0.0, seconds)
        self._player.seek(seconds)
        self.moved.emit()

    @Slot(float)
    def skip(self, seconds: float) -> None:
        """Go forwards, or backwards with a negative number."""
        self.seek(self.position + seconds)

    @Slot(float)
    def setRate(self, rate: float) -> None:  # noqa: N802
        """Play faster or slower, now and from now on."""
        self._preferences.change(playback_rate=rate)
        self._player.set_rate(rate)
        self.changed.emit()

    @Slot(float)
    def setVolume(self, volume: float) -> None:  # noqa: N802
        """Play louder or softer. Remembered once nobody moves it any more."""
        self._volume, self._muted = max(0.0, min(1.0, volume)), False
        self._player.set_volume(self._volume)
        self._keep_volume.start()
        self.changed.emit()

    @Slot()
    def toggleMuted(self) -> None:  # noqa: N802
        """Be silent, or be heard again. It goes on playing."""
        self._muted = not self._muted
        self._player.set_volume(0.0 if self._muted else self._volume)
        self.changed.emit()

    # ---- inside ----

    def _set(self, state: str) -> None:
        if state == "paused" and self._track is None:
            return
        self._state = state
        self.changed.emit()

    def _save_volume(self) -> None:
        self._preferences.change(volume=self._volume)

    def _as_file(self, sound: Path | bytes) -> Path:
        if isinstance(sound, bytes):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
                file.write(sound)
            self._file = sound = Path(file.name)
        return sound

    def _began(self) -> None:
        if self._track is None:
            return
        self._set("playing")
        if self._player.mute and not self._said_deaf:
            self._said_deaf = True
            self.failed.emit(_DEAF)

    def _ended(self) -> None:
        if self._track:
            on_end = self._track.on_end
            self.stop()
            if on_end:
                on_end()

    def _broken(self, words: str) -> None:
        if self._track:
            self.stop()
            self.failed.emit(_UNPLAYABLE.format(words).strip())

    def _release(self) -> None:
        track, self._track = self._track, None  # What the player says now is no news.
        self._player.stop()
        self._track = track
        if self._file:
            self._file.unlink(missing_ok=True)
            self._file = None
