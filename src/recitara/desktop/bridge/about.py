"""What this program is, whether it has what it needs, and what it is made of."""

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara import __version__
from recitara.about import INDEPENDENCE
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.licences import Component, components
from recitara.paths import home_dir, logs_dir

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = ("name", "version", "licence", "use")


@QmlElement
@QmlUncreatable("The settings have one.")
class AboutBridge(Bridge):
    """The page that ends the settings."""

    changed = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._licences = Rows(_FIELDS, key="name", parent=self)
        self._components: dict[str, Component] = {}
        self._needs(hub.services.health)

    @Property(str, constant=True)
    def version(self) -> str:
        """Which version this is."""
        return __version__

    @Property(str, constant=True)
    def independence(self) -> str:
        """That nobody whose name appears in the window is behind this program."""
        return INDEPENDENCE

    @Property(str, notify=changed)
    def missing(self) -> str:
        """What to do about ffmpeg, if it is not there."""
        health = self.hub.services.health.value
        if health is None or health.ffmpeg:
            return ""
        return health.ffmpeg_help or "Install ffmpeg and start Recitara again."

    @Property(str, constant=True)
    def folder(self) -> str:
        """Where books, recordings and voices are kept."""
        return str(home_dir())

    @Slot()
    def openFolder(self) -> None:  # noqa: N802
        """Show that folder in the file manager."""
        self._open(home_dir())

    @Slot()
    def openLogs(self) -> None:  # noqa: N802
        """Show the folder with the logs."""
        self._open(logs_dir())

    def _open(self, folder: Path) -> None:
        from PySide6.QtGui import QDesktopServices

        if not folder.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            self.hub.notices.problem(f"The folder could not be shown. It is {folder}")

    # ---- licences ----

    @Property(QObject, constant=True)
    def licences(self) -> QObject:
        """Everything Recitara is made of: ``name``, ``version``, ``licence``, ``use``."""
        return self._licences

    @Slot()
    def findLicences(self) -> None:  # noqa: N802
        """Look for them. There are dozens of files to read, so not before somebody asks."""

        def show(found: tuple[Component, ...]) -> None:
            self._components = {part.name: part for part in found}
            self._licences.show([{name: getattr(part, name) for name in _FIELDS} for part in found])
            self._update()

        if not self._components:
            self._do("licences", lambda _: components(), show)

    @Slot(str, result=str)
    def licenceText(self, name: str) -> str:  # noqa: N802
        """Return the licence of one of them."""
        part = self._components.get(name)
        return part.text() if part else ""
