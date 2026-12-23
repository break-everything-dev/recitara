"""The one loudspeaker of the window. Starting a sound always ends the one before."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.link import Link
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.preferences import PreferenceStore
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_UNPLAYABLE = "This sound could not be played. {}"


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


@QmlElement
@QmlUncreatable("The window has one.")
class Loudspeaker(QObject):
    """Plays tracks. Pages compare ``track`` with the id of theirs to know what it does."""

    changed = Signal()
    moved = Signal()
    failed = Signal(str)

    def __init__(
        self, link: Link, preferences: PreferenceStore, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._link = link
        self._preferences = preferences
        self._track: Track | None = None
        self._state = "idle"
        self._start = 0.0
        self._player: QMediaPlayer | None = None
        self._output: QAudioOutput | None = None
        self._file: Path | None = None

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
    def state(self) -> str:
        """``idle``, ``loading``, ``playing`` or ``paused``."""
        return self._state

    @Property(float, notify=moved)
    def position(self) -> float:
        """Seconds since the beginning."""
        return self._player.position() / 1000 if self._player and self._track else 0.0

    @Property(float, notify=moved)
    def duration(self) -> float:
        """Length in seconds, or 0 while it is not known."""
        return self._player.duration() / 1000 if self._player and self._track else 0.0

    @Property(float, notify=changed)
    def rate(self) -> float:
        """How fast it plays, 1 being the pace of the recording."""
        return self._preferences.value.playback_rate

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
                self._load(sound)

        def refused(error: RecitaraError) -> None:
            if self._track is track:
                self.stop()
                self.failed.emit(str(error))

        self._link.ask(track.make, ready, refused)

    @Slot()
    def playOrPause(self) -> None:  # noqa: N802
        """Pause, or play on."""
        if self._player and self._state == "playing":
            self._player.pause()
        elif self._player and self._state == "paused":
            self._player.play()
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
        if self._player and self._track:
            end = self._player.duration() or seconds * 1000
            self._player.setPosition(int(max(0, min(seconds * 1000, end))))

    @Slot(float)
    def skip(self, seconds: float) -> None:
        """Go forwards, or backwards with a negative number."""
        self.seek(self.position + seconds)

    @Slot(float)
    def setRate(self, rate: float) -> None:  # noqa: N802
        """Play faster or slower, now and from now on."""
        self._preferences.change(playback_rate=rate)
        if self._player:
            self._player.setPlaybackRate(rate)
        self.changed.emit()

    # ---- inside ----

    def _set(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _ensure_player(self) -> QMediaPlayer:
        """Build the player when it is first needed: its libraries are large."""
        if self._player is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            self._output = QAudioOutput(self)
            self._player = QMediaPlayer(self)
            self._player.setAudioOutput(self._output)
            self._player.playbackStateChanged.connect(self._playback_changed)
            self._player.mediaStatusChanged.connect(self._status_changed)
            self._player.errorOccurred.connect(self._error)
            self._player.positionChanged.connect(lambda _: self.moved.emit())
            self._player.durationChanged.connect(lambda _: self.moved.emit())
        return self._player

    def _load(self, sound: Path | bytes) -> None:
        if isinstance(sound, bytes):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
                file.write(sound)
            self._file = sound = Path(file.name)
        player = self._ensure_player()
        player.setSource(QUrl.fromLocalFile(str(sound)))
        player.setPlaybackRate(self.rate)
        player.play()

    def _playback_changed(self) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        assert self._player is not None
        state, kinds = self._player.playbackState(), QMediaPlayer.PlaybackState
        if not self._track:
            return
        if state == kinds.PlayingState:
            if self._start:
                self.seek(self._start)
                self._start = 0.0
            self._set("playing")
        elif state == kinds.PausedState:
            self._set("paused")

    def _status_changed(self) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        assert self._player is not None
        if self._track and self._player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
            on_end = self._track.on_end
            self.stop()
            if on_end:
                on_end()

    def _error(self, _: object, words: str) -> None:
        if self._track:
            self.stop()
            self.failed.emit(_UNPLAYABLE.format(words).strip())

    def _release(self) -> None:
        track, self._track = self._track, None
        if self._player:
            self._player.stop()
            self._player.setSource(QUrl())
        self._track = track
        if self._file:
            self._file.unlink(missing_ok=True)
            self._file = None
