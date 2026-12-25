"""The settings: how the window looks and behaves, and the pages about everything else."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.about import AboutBridge
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.checkup import CheckupBridge
from recitara.desktop.bridge.defaults import DefaultsBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.internet import InternetBridge
from recitara.desktop.bridge.navigation import Place
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.work import WorkBridge
from recitara.desktop.menu_entry import (
    add_menu_entry,
    has_menu_entry,
    menu_entry_possible,
    remove_menu_entry,
)
from recitara.desktop.model.settings import GROUPS, group_of
from recitara.desktop.preferences import Motion, OnClose, ThemeChoice

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


def _options(words: dict[Any, tuple[str, str]]) -> list[dict[str, Any]]:
    return [
        {"value": getattr(choice, "value", choice), "text": text, "hint": hint}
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
TEXT_SIZES = {
    0.9: ("Small", ""),
    1.0: ("Normal", ""),
    1.15: ("Large", ""),
    1.3: ("Very large", ""),
}


@QmlElement
@QmlUncreatable("The window has one.")
class SettingsBridge(Bridge):
    """What can be set. Everything takes effect at once; there is no button to save."""

    changed = Signal()

    def __init__(
        self, hub: Hub, title_of: Callable[[str], str], parent: QObject | None = None
    ) -> None:
        super().__init__(hub, parent)
        self._title_of = title_of
        self._work: WorkBridge | None = None
        self._checkup: CheckupBridge | None = None
        self._defaults: DefaultsBridge | None = None
        self._internet: InternetBridge | None = None
        self._about: AboutBridge | None = None
        self._open = True
        hub.preferences.watch(self._update)
        hub.navigation.changed.connect(self._turn)
        self._update()

    def _turn(self) -> None:
        was_open, self._open = self._open, self.hub.navigation.place.page == "settings"
        if self._open:
            if not was_open:
                self.hub.services.refresh()
            self._update()

    # ---- groups ----

    @Property("QVariantList", constant=True)
    def groups(self) -> list[dict[str, str]]:
        """The pages of the settings: ``group``, ``label``, ``symbol``, ``title``, ``about``."""
        return [{"group": group.value, **words._asdict()} for group, words in GROUPS.items()]

    @Property(str, notify=changed)
    def group(self) -> str:
        """The page that is open."""
        return group_of(self.hub.navigation.place.part).value

    @Slot(str)
    def openGroup(self, group: str) -> None:  # noqa: N802
        """Turn to another page. Going back leaves the settings and not just the page."""
        self.hub.navigation.go(Place("settings", part=group), instead=True)

    @Property(DefaultsBridge, constant=True)
    def defaults(self) -> Bridge:
        """What the service remembers: engine, model, keys, sounds."""
        self._defaults = self._defaults or DefaultsBridge(self.hub, self)
        return self._defaults

    @Property(InternetBridge, constant=True)
    def internet(self) -> Bridge:
        """What goes over the internet."""
        self._internet = self._internet or InternetBridge(self.hub, self)
        return self._internet

    @Property(AboutBridge, constant=True)
    def about(self) -> Bridge:
        """What this program is and what it is made of."""
        self._about = self._about or AboutBridge(self.hub, self)
        return self._about

    @Property(WorkBridge, constant=True)
    def work(self) -> Bridge:
        """What goes on in the background, and what did."""
        self._work = self._work or WorkBridge(self.hub, self._title_of, self)
        return self._work

    @Property(CheckupBridge, constant=True)
    def checkup(self) -> Bridge:
        """Whether everything is in place."""
        self._checkup = self._checkup or CheckupBridge(self.hub, self)
        return self._checkup

    # ---- the window ----

    @Property("QVariantList", constant=True)
    def themes(self) -> list[dict[str, Any]]:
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
    def textSizes(self) -> list[dict[str, Any]]:  # noqa: N802
        """How large letters can be."""
        return _options(TEXT_SIZES)

    @Property(float, notify=changed)
    def textSize(self) -> float:  # noqa: N802
        """How large they are now."""
        return self.hub.preferences.value.text_scale

    @Slot(float)
    def setTextSize(self, scale: float) -> None:  # noqa: N802
        """Make letters larger or smaller."""
        self.hub.preferences.change(text_scale=scale)

    @Property("QVariantList", constant=True)
    def closings(self) -> list[dict[str, Any]]:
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
    def motions(self) -> list[dict[str, Any]]:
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

    @Property(bool, constant=True)
    def menuPossible(self) -> bool:  # noqa: N802
        """Whether this system has a menu of programs we can write into."""
        return menu_entry_possible()

    @Property(bool, notify=changed)
    def inMenu(self) -> bool:  # noqa: N802
        """Whether Recitara is in that menu."""
        return has_menu_entry()

    @Slot(bool)
    def setInMenu(self, wanted: bool) -> None:  # noqa: N802
        """Put it there, or take it out."""
        self._do(
            "menu",
            lambda _: add_menu_entry() if wanted else remove_menu_entry(),
            lambda _: self._update(),
            said="Recitara is in the menu now." if wanted else "Recitara is no longer in the menu.",
        )
