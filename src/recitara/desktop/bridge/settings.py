"""The settings: how the window looks and behaves; engines, models and keys."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.preferences import Motion, OnClose, ThemeChoice

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


def _options(words: dict[Any, tuple[str, str]]) -> list[dict[str, str]]:
    return [
        {"value": choice.value, "text": text, "hint": hint}
        for choice, (text, hint) in words.items()
    ]


THEMES = {
    ThemeChoice.SYSTEM: ("Like the system", ""),
    ThemeChoice.LIGHT: ("Light", ""),
    ThemeChoice.DARK: ("Dark", ""),
    ThemeChoice.DESKTOP: ("System colours", ""),
}
CLOSING = {
    OnClose.KEEP_WHILE_WORKING: (
        "Keep running only while a book is being made",
        "Closing the window never stops a recording. Once nothing is left to do, Recitara quits.",
    ),
    OnClose.KEEP: (
        "Keep running in the background",
        "The window is back at once when you need it.",
    ),
    OnClose.QUIT: (
        "Quit",
        "If that would stop a recording, you are asked first.",
    ),
}
MOTION = {
    Motion.SYSTEM: ("Like the system", ""),
    Motion.FULL: ("On", ""),
    Motion.REDUCED: ("Reduced", ""),
}


@QmlElement
@QmlUncreatable("The window has one.")
class SettingsBridge(Bridge):
    """What can be set. Everything takes effect at once; there is no button to save."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        hub.preferences.watch(self._update)
        self._update()

    # ---- the window ----

    @Property("QVariantList", constant=True)
    def themes(self) -> list[dict[str, str]]:
        """Where colours can come from."""
        return _options(THEMES)

    @Property(str, notify=changed)
    def theme(self) -> str:
        """Where they come from now."""
        return self.hub.preferences.value.theme.value

    @Slot(str)
    def setTheme(self, theme: str) -> None:  # noqa: N802
        """Take the colours from somewhere else."""
        self.hub.preferences.change(theme=theme)

    @Property("QVariantList", constant=True)
    def closings(self) -> list[dict[str, str]]:
        """What closing the window can mean."""
        return _options(CLOSING)

    @Property(str, notify=changed)
    def closing(self) -> str:
        """What it means now."""
        return self.hub.preferences.value.on_close.value

    @Slot(str)
    def setClosing(self, closing: str) -> None:  # noqa: N802
        """Let it mean something else."""
        self.hub.preferences.change(on_close=closing)

    @Property(bool, notify=changed)
    def alwaysInTray(self) -> bool:  # noqa: N802
        """Whether the icon in the system tray is there while the window is open, too."""
        return self.hub.preferences.value.always_in_tray

    @Slot(bool)
    def setAlwaysInTray(self, always: bool) -> None:  # noqa: N802
        """Show the icon always, or only in the background."""
        self.hub.preferences.change(always_in_tray=always)

    @Property("QVariantList", constant=True)
    def motions(self) -> list[dict[str, str]]:
        """How much may move."""
        return _options(MOTION)

    @Property(str, notify=changed)
    def motion(self) -> str:
        """How much moves now."""
        return self.hub.preferences.value.motion.value

    @Slot(str)
    def setMotion(self, motion: str) -> None:  # noqa: N802
        """Let more or less move."""
        self.hub.preferences.change(motion=motion)
