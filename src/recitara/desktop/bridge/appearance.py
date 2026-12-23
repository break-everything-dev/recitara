"""Gives QML its colours, and follows the desktop while the window is open."""

from PySide6.QtCore import QEvent, QObject, Qt, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtQml import QmlElement, QmlSingleton, QQmlEngine

from recitara.desktop.bridge.qt import Property
from recitara.desktop.model.colour import Colour
from recitara.desktop.model.cover import NO_BOOK, Cloth, binding_for
from recitara.desktop.model.palette import DesktopColours, Palette, palette, voice_colours
from recitara.desktop.preferences import Motion, PreferenceStore, ThemeChoice

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_NEEDS = ("motionPreferenceChanged", "contrastPreferenceChanged")
"""How Qt says that what people need has changed on the desktop."""


def _qcolor(value: Colour) -> QColor:
    return QColor.fromRgbF(*value)


def _colour(value: QColor) -> Colour:
    return Colour(value.redF(), value.greenF(), value.blueF(), value.alphaF())


@QmlElement
@QmlSingleton
class Appearance(QObject):
    """The one source of colours. ``Theme.qml`` gives them their names and types."""

    changed = Signal()

    _instance: "Appearance | None" = None

    def __init__(self, preferences: PreferenceStore, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._preferences = preferences
        self._cloth = NO_BOOK
        self._colours: dict[str, QColor] = {}
        self._voices: dict[str, dict[str, QColor]] = {}
        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication), "colours need an application"
        self._app = app
        app.installEventFilter(self)
        self._hints = app.styleHints()
        self._hints.colorSchemeChanged.connect(self._refresh)
        for signal in _NEEDS:
            if hasattr(self._accessibility(), signal):
                getattr(self._accessibility(), signal).connect(self._refresh)
        preferences.watch(self._refresh)
        Appearance._instance = self
        self._refresh()

    @staticmethod
    def create(engine: QQmlEngine) -> "Appearance":
        """Hand the one instance to an engine that imports it."""
        instance = Appearance._instance
        assert instance is not None, "make an Appearance before loading any QML"
        QQmlEngine.setObjectOwnership(instance, QQmlEngine.ObjectOwnership.CppOwnership)
        return instance

    def close(self) -> None:
        """Follow the desktop no longer. The application lives on, and would go on telling us."""
        self._app.removeEventFilter(self)
        self._hints.colorSchemeChanged.disconnect(self._refresh)
        for signal in _NEEDS:
            if hasattr(self._accessibility(), signal):
                getattr(self._accessibility(), signal).disconnect(self._refresh)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Notice when the desktop changes its colours. Every menu is told, too: once will do."""
        if watched is self._app and event.type() == QEvent.Type.ApplicationPaletteChange:
            self._refresh()
        return False

    @property
    def palette_name(self) -> str:
        """``light``, ``dark`` or ``desktop``."""
        choice = self._preferences.value.theme
        if choice is ThemeChoice.SYSTEM:
            if self._wants("contrastPreference", "HighContrast"):
                return "desktop"
            scheme = self._hints.colorScheme()
            return "dark" if scheme == Qt.ColorScheme.Dark else "light"
        return choice.value

    def _accessibility(self) -> object:
        """What people need, as set on the desktop. Older versions of Qt cannot tell."""
        # Asked for anew each time: Qt for Python lets go of the object behind an old one.
        return self._hints.accessibility() if hasattr(self._hints, "accessibility") else None

    def _wants(self, preference: str, value: str) -> bool:
        asked = getattr(self._accessibility(), preference, None)
        return asked is not None and asked().name == value

    @Slot()
    def _refresh(self) -> None:
        self._tell_qt()
        colours: Palette = palette(self.palette_name, self._cloth, self._desktop())
        # Worked out once and not whenever QML asks: every name on a page asks for its pen.
        self._colours = {name: _qcolor(value) for name, value in colours.items()}
        self._voices = {
            str(hue): {part: _qcolor(value) for part, value in pen.items()}
            for hue, pen in voice_colours(colours).items()
        }
        self.changed.emit()

    def _tell_qt(self) -> None:
        """Let title bars and the menus of the system follow our choice, where Qt can."""
        choice = self._preferences.value.theme
        wanted = {
            ThemeChoice.LIGHT: Qt.ColorScheme.Light,
            ThemeChoice.DARK: Qt.ColorScheme.Dark,
        }.get(choice, Qt.ColorScheme.Unknown)
        if getattr(self, "_told", Qt.ColorScheme.Unknown) != wanted:
            self._told = wanted
            self._hints.setColorScheme(wanted)

    def _desktop(self) -> DesktopColours:
        given, role = self._app.palette(), QPalette.ColorRole
        return DesktopColours(
            window=_colour(given.color(role.Window)),
            window_text=_colour(given.color(role.WindowText)),
            base=_colour(given.color(role.Base)),
            alternate_base=_colour(given.color(role.AlternateBase)),
            placeholder_text=_colour(given.color(role.PlaceholderText)),
            highlight=_colour(given.color(role.Highlight)),
            highlighted_text=_colour(given.color(role.HighlightedText)),
        )

    def bind(self, title: str | None) -> None:
        """Take the colours of a book, or those of the library for ``None``."""
        cloth: Cloth = binding_for(title).cloth if title else NO_BOOK
        if cloth != self._cloth:
            self._cloth = cloth
            self._refresh()

    @Property("QVariantMap", notify=changed)
    def colours(self) -> dict[str, QColor]:
        """Every colour, by name."""
        return self._colours

    @Property("QVariantMap", notify=changed)
    def voices(self) -> dict[str, dict[str, QColor]]:
        """The highlighter pens, by hue."""
        return self._voices

    @Property(bool, notify=changed)
    def reducedMotion(self) -> bool:  # noqa: N802
        """Whether things should change without moving."""
        choice = self._preferences.value.motion
        if choice is Motion.SYSTEM:
            return self._wants("motionPreference", "ReducedMotion")
        return choice is Motion.REDUCED

    @Property(float, notify=changed)
    def textScale(self) -> float:  # noqa: N802
        """How large letters are, 1 being the usual size."""
        return self._preferences.value.text_scale
