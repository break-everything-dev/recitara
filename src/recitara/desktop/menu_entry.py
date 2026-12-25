"""Puts the window into the menu of the desktop, and takes it out again. Linux only."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from recitara.paths import home_dir
from recitara.ports import RecitaraError

APP_ID = "recitara"
"""Name of the entry, and what the window calls itself, so that the two are matched."""

_ICON = Path(__file__).parent / "icons" / "recitara.svg"
_ENTRY = """[Desktop Entry]
Type=Application
Version=1.5
Name=Recitara
GenericName=Audiobook maker
Comment=Turn books into full-cast audiobooks
Exec={command}
Icon={id}
Terminal=false
Categories=AudioVideo;Audio;
Keywords=audiobook;book;voice;speech;reading;
StartupNotify=true
StartupWMClass={id}
SingleMainWindow=true
Actions=new;settings;

[Desktop Action new]
Name=New Audiobook
Exec={command} --page new

[Desktop Action settings]
Name=Settings
Exec={command} --page settings
"""


def _data_folder() -> Path:
    given = os.environ.get("XDG_DATA_HOME", "")
    return Path(given) if Path(given).is_absolute() else Path.home() / ".local/share"


def _places() -> tuple[Path, Path]:
    data = _data_folder()
    return (
        data / "applications" / f"{APP_ID}.desktop",
        data / "icons/hicolor/scalable/apps" / f"{APP_ID}.svg",
    )


def _command() -> str:
    """Return how to start the window from anywhere, quoted as the standard wants it."""
    beside = Path(sys.executable).parent / "recitara-window"
    parts = [str(beside)] if beside.exists() else [sys.executable, "-m", "recitara.desktop"]
    if os.environ.get("RECITARA_HOME"):
        # The menu knows nothing of the terminal's settings and would open an empty library.
        parts = ["env", f"RECITARA_HOME={home_dir().absolute()}", *parts]
    return " ".join(_quoted(part) for part in parts)


def _quoted(part: str) -> str:
    escaped = "".join(f"\\{c}" if c in '"`$\\' else c for c in part)
    # A backslash is special once more in a .desktop file, and so is a per cent sign.
    escaped = escaped.replace("\\", "\\\\").replace("%", "%%")
    return f'"{escaped}"'


def menu_entry_possible() -> bool:
    """Whether this system has a menu we can write into."""
    return sys.platform.startswith("linux")


def has_menu_entry() -> bool:
    """Whether the current user has an entry that we made."""
    return menu_entry_possible() and _places()[0].exists()


def menu_entry_files() -> list[Path]:
    """Return the files that make the entry, as far as they are there."""
    return [path for path in _places() if path.exists()] if menu_entry_possible() else []


def _only_on_linux() -> None:
    if not menu_entry_possible():
        raise RecitaraError(
            "Menu entries can only be made on Linux. Elsewhere, start the window with "
            "`recitara-window` and pin it to the Dock or the taskbar."
        )


def add_menu_entry() -> Path:
    """Make an entry for the current user, or renew it, and return where it is."""
    _only_on_linux()
    entry, icon = _places()
    entry.parent.mkdir(parents=True, exist_ok=True)
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_ICON, icon)
    entry.write_text(_ENTRY.format(command=_command(), id=APP_ID), encoding="utf-8")
    _tell_the_desktop(entry.parent)
    return entry


def remove_menu_entry() -> bool:
    """Take the entry away again. ``False`` if there was none."""
    _only_on_linux()
    entry, icon = _places()
    known = entry.exists()
    entry.unlink(missing_ok=True)
    icon.unlink(missing_ok=True)
    if known:
        _tell_the_desktop(entry.parent)
    return known


def _tell_the_desktop(applications: Path) -> None:
    """Let the menu notice at once. Most desktops look by themselves."""
    program = shutil.which("update-desktop-database")
    if program:
        subprocess.run([program, "-q", str(applications)], check=False, timeout=20)
