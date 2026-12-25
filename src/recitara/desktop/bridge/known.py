"""Words that never change, for controls that are used on every page."""

from PySide6.QtCore import QObject
from PySide6.QtQml import QmlElement, QmlSingleton, QQmlEngine

from recitara.contract.wording.basis import BASIS_WORDS
from recitara.desktop.bridge.qt import Property

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlSingleton
class Known(QObject):
    """How we say where knowledge comes from, by ``basis``."""

    @staticmethod
    def create(_: QQmlEngine) -> "Known":
        """Make one for an engine."""
        return Known()

    @Property("QVariantMap", constant=True)
    def labels(self) -> dict[str, str]:
        """Return "From the book" and so on."""
        return {basis.value: words.label for basis, words in BASIS_WORDS.items()}

    @Property("QVariantMap", constant=True)
    def meanings(self) -> dict[str, str]:
        """What each of them means, in a sentence."""
        return {basis.value: words.meaning for basis, words in BASIS_WORDS.items()}
