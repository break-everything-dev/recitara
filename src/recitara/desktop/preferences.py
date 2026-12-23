"""What the window remembers: looks, behaviour, and where it was on the screen.

Everything about books is the service's business. This file is about the window only.
"""

import logging
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from pydantic import Field, ValidationError

from recitara.domain.base import Model
from recitara.paths import home_dir

log = logging.getLogger(__name__)


class ThemeChoice(StrEnum):
    """Where the colours come from."""

    SYSTEM = "system"
    """Light or dark, whichever the desktop is set to."""
    LIGHT = "light"
    DARK = "dark"
    DESKTOP = "desktop"
    """The desktop's own palette."""


class Motion(StrEnum):
    """Whether things may move."""

    SYSTEM = "system"
    FULL = "full"
    REDUCED = "reduced"


class OnClose(StrEnum):
    """What happens when the window is closed."""

    KEEP = "keep"
    """Go on in the background."""
    KEEP_WHILE_WORKING = "keep_while_working"
    """Go on in the background only while a book is being made."""
    QUIT = "quit"


class Place(Model):
    """Where the window was, in logical pixels."""

    x: int
    y: int
    width: int
    height: int
    maximised: bool = False


class WindowPreferences(Model):
    """The settings of the window."""

    theme: ThemeChoice = ThemeChoice.SYSTEM
    motion: Motion = Motion.SYSTEM
    text_scale: float = Field(default=1.0, ge=0.8, le=1.5, description="1 is the usual size")
    on_close: OnClose = OnClose.KEEP_WHILE_WORKING
    always_in_tray: bool = Field(
        default=False, description="Show the tray icon while the window is open, too"
    )
    explained_background: bool = Field(
        default=False, description="Whether we have said where a closed window goes"
    )
    playback_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    volume: float = Field(default=1.0, ge=0, le=1)
    place: Place | None = None


class PreferenceStore:
    """Holds the preferences and writes every change to ``window.json``.

    A damaged or missing file means the defaults: nothing in it is worth stopping for.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or home_dir() / "window.json"
        self._watchers: list[Callable[[], None]] = []
        self.value = self._read()

    @property
    def folder(self) -> Path:
        """Where they are kept."""
        return self._path.parent

    def _read(self) -> WindowPreferences:
        try:
            return WindowPreferences.model_validate_json(self._path.read_bytes())
        except FileNotFoundError:
            return WindowPreferences()
        except (OSError, ValidationError):
            log.warning("the settings of the window could not be read and start afresh")
            return WindowPreferences()

    def watch(self, callback: Callable[[], None]) -> None:
        """Call back after every change."""
        self._watchers.append(callback)

    def change(self, **changes: object) -> None:
        """Set some of the preferences, by name, and remember them."""
        known = self.value.model_dump() | changes
        value = WindowPreferences.model_validate(known)
        if value == self.value:
            return
        self.value = value
        self._write()
        for callback in self._watchers:
            callback()

    def _write(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_suffix(".tmp")
            temporary.write_text(self.value.model_dump_json(indent=2), encoding="utf-8")
            temporary.replace(self._path)
        except OSError as error:
            log.warning("the settings of the window could not be written: %s", error)
