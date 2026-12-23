"""Shows folders in the file manager of the desktop."""

from pathlib import Path

from PySide6.QtCore import QUrl

from recitara.desktop.bridge.notices import Notices


def open_folder(notices: Notices, folder: str, missing: str) -> None:
    """Open a folder. ``missing`` is said if it is not there."""
    from PySide6.QtGui import QDesktopServices

    if not Path(folder).is_dir():
        notices.tell(missing)
    elif not QDesktopServices.openUrl(QUrl.fromLocalFile(folder)):
        notices.problem(f"The folder could not be shown. It is {folder}")
