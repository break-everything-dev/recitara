"""Plays a sound file. Everything that has to do with Qt's own player is in here."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, QTimer, QUrl, Signal

if TYPE_CHECKING:
    from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer

log = logging.getLogger(__name__)

_NO_LIBRARY = (
    "This computer lacks something Qt needs to play sound ({}). On Linux it usually comes with "
    "the packages of PipeWire or PulseAudio."
)

_WATCH_MS = 1000
_STILL_S = 2.5
"""So long without a step forward is no hiccup: the device is gone."""
_LAST_S = 1.5
"""Nobody can go nearer to the end than this: Qt fails to find the last blocks of a FLAC file."""
_NOTHING_IN_IT = "There is no sound in this file that could be played here."


class Player(QObject):
    """One file at a time, at any pace.

    Without a sound device it keeps time all the same, so that a page can be followed; ``mute``
    says that nothing can be heard.
    """

    playing = Signal()
    paused = Signal()
    ended = Signal()
    failed = Signal(str)
    moved = Signal()
    devices_changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._player: QMediaPlayer | None = None
        self._output: QAudioOutput | None = None
        self._devices: QMediaDevices | None = None
        self._start = 0.0
        self._loaded = False
        self._rate, self._volume = 1.0, 1.0
        self._moved_at = 0.0
        self._watch = QTimer(self, interval=_WATCH_MS)
        self._watch.timeout.connect(self._do_not_stand_still)

    # ---- what it does ----

    def play(self, file: Path, start: float = 0.0) -> None:
        """Play a file from ``start`` seconds on."""
        if not self._ensure():
            return
        assert self._player is not None
        self._start, self._loaded = start, False
        self._player.setSource(QUrl.fromLocalFile(str(file)))
        self._player.setPlaybackRate(self._rate)
        # With a place to begin at, it starts once the file is open: the first words of the
        # chapter would be heard otherwise.
        if not start:
            self._player.play()

    def resume(self) -> None:
        """Play on."""
        if self._player:
            self._player.play()

    def pause(self) -> None:
        """Pause."""
        if self._player:
            self._player.pause()

    def stop(self) -> None:
        """Stop, and let go of the file."""
        if self._player:
            self._loaded = False
            self._player.stop()
            self._player.setSource(QUrl())

    def seek(self, seconds: float) -> None:
        """Go to a place."""
        if self._player:
            if not self._loaded:
                self._start = seconds
                return
            end = self.duration - _LAST_S if self.duration else seconds
            self._player.setPosition(int(1000 * max(0.0, min(seconds, end))))

    def set_rate(self, rate: float) -> None:
        """Play faster or slower. Voices keep their pitch."""
        self._rate = rate
        if self._player:
            self._player.setPlaybackRate(rate)

    def set_volume(self, volume: float) -> None:
        """Set the volume, from 0 to 1 as the ear hears it."""
        self._volume = volume
        if self._output:
            from PySide6.QtMultimedia import QtAudio

            scale = QtAudio.VolumeScale
            linear = QtAudio.convertVolume(
                volume, scale.LogarithmicVolumeScale, scale.LinearVolumeScale
            )
            self._output.setVolume(linear)

    # ---- how it is ----

    @property
    def position(self) -> float:
        """Seconds since the beginning."""
        if self._player is None or not self._loaded:
            return self._start
        return self._player.position() / 1000

    @property
    def duration(self) -> float:
        """Length in seconds, or 0 while it is not known."""
        return self._player.duration() / 1000 if self._player else 0.0

    @property
    def mute(self) -> bool:
        """Whether there is nothing to hear with. Known once something was played."""
        return self._output is not None and self._output.device().isNull()

    # ---- inside ----

    def _ensure(self) -> bool:
        """Build Qt's player when it is first needed: its libraries are large."""
        if self._player is not None:
            return True
        try:
            from PySide6.QtMultimedia import QMediaDevices, QMediaPlayer
        except ImportError as error:
            log.warning("no sound: %s", error)
            self.failed.emit(_NO_LIBRARY.format(error))
            return False
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._follow_device)
        self._player = QMediaPlayer(self)
        self._connect_output()
        if hasattr(self._player, "setPitchCompensation"):
            self._player.setPitchCompensation(True)
        self._player.playbackStateChanged.connect(self._state_changed)
        self._player.mediaStatusChanged.connect(self._status_changed)
        self._player.errorOccurred.connect(self._error)
        self._player.positionChanged.connect(self._has_moved)
        self._player.durationChanged.connect(lambda _: self.moved.emit())
        return True

    def _follow_device(self) -> None:
        """Go over to the headphones that were just plugged in, or back to the loudspeakers."""
        from PySide6.QtMultimedia import QMediaDevices

        if self._output and self._output.device() != QMediaDevices.defaultAudioOutput():
            self._connect_output()
        self.devices_changed.emit()

    def _connect_output(self) -> None:
        """Play on whatever device is the usual one now."""
        from PySide6.QtMultimedia import QAudioOutput, QMediaDevices

        assert self._player is not None
        if self._output:
            # First, or the end of the old one would silence the new one, too.
            self._player.setAudioOutput(None)  # type: ignore[arg-type]
            self._output.deleteLater()
        self._output = QAudioOutput(QMediaDevices.defaultAudioOutput(), self)
        self.set_volume(self._volume)
        self._player.setAudioOutput(self._output)

    def _do_not_stand_still(self) -> None:
        """Take up the sound again if its device was pulled out: Qt then waits without a word."""
        if time.monotonic() - self._moved_at > _STILL_S:
            log.info("the sound stands still, so it gets a new device")
            self._moved_at = time.monotonic()
            self._connect_output()

    def _has_moved(self) -> None:
        self._moved_at = time.monotonic()
        self.moved.emit()

    def _state_changed(self, state: Any) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        self._moved_at = time.monotonic()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self._watch.start()
            self.playing.emit()
            return
        self._watch.stop()
        if state == QMediaPlayer.PlaybackState.PausedState:
            self.paused.emit()

    def _status_changed(self, status: Any) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        assert self._player is not None
        kinds = QMediaPlayer.MediaStatus
        if status in {kinds.LoadedMedia, kinds.BufferedMedia} and not self._loaded:
            self._loaded = True
            if not self._player.hasAudio() or self._player.duration() <= 0:
                # A damaged file, or nothing here that understands it. It would "play" forever.
                self.failed.emit(_NOTHING_IN_IT)
                return
            if self._start:
                self.seek(self._start)
                self._player.play()
        elif status == kinds.EndOfMedia:
            self.ended.emit()

    def _error(self, _: object, words: str) -> None:
        self.failed.emit(words)
