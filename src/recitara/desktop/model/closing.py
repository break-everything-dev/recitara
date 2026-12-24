"""What happens when somebody closes the window or wants to quit."""

from enum import Enum, auto

from recitara.desktop.preferences import OnClose


class Farewell(Enum):
    """What to do with a window that is asked to go."""

    HIDE = auto()
    """Take it off the screen; an icon in the system tray stays."""
    MINIMISE = auto()
    """There is no tray, so a hidden window would be lost."""
    ASK = auto()
    """Something would be stopped by it."""
    QUIT = auto()


def on_close(setting: OnClose, *, working: bool, has_tray: bool) -> Farewell:
    """Decide what closing the window means."""
    if setting is OnClose.KEEP or (setting is OnClose.KEEP_WHILE_WORKING and working):
        return Farewell.HIDE if has_tray else Farewell.MINIMISE
    return on_quit(working=working)


def on_quit(*, working: bool) -> Farewell:
    """Decide what quitting means, by Ctrl+Q or from the tray."""
    return Farewell.ASK if working else Farewell.QUIT
