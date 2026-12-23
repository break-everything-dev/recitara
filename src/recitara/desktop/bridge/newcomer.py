"""The form for somebody whom the reading missed. The pages Script and Cast share it."""

from collections.abc import Callable
from typing import TypeAlias

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.casts import VoiceKind
from recitara.contract.requests import NewCharacterRequest
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.domain.cast import Character

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

Join: TypeAlias = Callable[
    [NewCharacterRequest, str, Callable[[Character], None], Callable[[str], None]], None
]
"""How a page adds somebody: the request, the id of their line or nothing, and whom to tell."""


@QmlElement
@QmlUncreatable("The bridge of a page has it.")
class NewcomerBridge(QObject):
    """Takes down who they are. What was typed stays until they have joined."""

    changed = Signal()
    wanted = Signal(str, str)
    """Somebody new is asked for: the id of the line they say and its words, or nothing."""
    joined = Signal(str)
    """They are in the cast, by this id."""

    def __init__(self, join: Join, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._join = join
        self._busy = False
        self._problem = ""

    @Slot()
    @Slot(str, str)
    def begin(self, line: str = "", words: str = "") -> None:
        """Ask who it is."""
        self._set(busy=self._busy, problem="")
        self.wanted.emit(line, words)

    @Property("QVariantList", constant=True)
    def voices(self) -> list[dict[str, str]]:
        """What kind of voice they can have."""
        return [{"value": kind.value, "text": f"A {kind.value}"} for kind in VoiceKind]

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        """Whether somebody is joining right now."""
        return self._busy

    @Property(str, notify=changed)
    def problem(self) -> str:
        """Why they could not join."""
        return self._problem

    @Slot(str, str, int, str)
    def add(self, name: str, voice: str, age: int, line: str) -> None:
        """Let them join the cast. An ``age`` of 0 means that nobody knows it."""
        if self._busy or not name.strip():
            return
        self._set(busy=True, problem="")
        request = NewCharacterRequest(name=name.strip(), voice=VoiceKind(voice), age=age or None)
        self._join(request, line, self._joined, lambda why: self._set(busy=False, problem=why))

    def _joined(self, character: Character) -> None:
        self._set(busy=False, problem="")
        self.joined.emit(character.id)

    def _set(self, *, busy: bool, problem: str) -> None:
        self._busy, self._problem = busy, problem
        self.changed.emit()
