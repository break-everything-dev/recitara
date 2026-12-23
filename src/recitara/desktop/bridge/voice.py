"""How the open character sounds, attribute by attribute, and finding another voice."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.character_changes import Change, describe, set_attribute
from recitara.desktop.model.phases import Outcome, outcome, voice_of
from recitara.desktop.model.voice_editing import (
    GENDERS,
    LABELS,
    MAX_TIMBRES,
    SCALES,
    TIMBRES,
    accents,
    summary_of,
    toggled,
)
from recitara.domain.voice import EngineVoice, Timbre, VoiceDesign

if TYPE_CHECKING:
    from recitara.desktop.bridge.character import CharacterBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = ("attribute", "label", "words", "basis", "reason", "quotes", "value")


@QmlElement
@QmlUncreatable("The panel of a character has one.")
class VoiceBridge(QObject):
    """The description of a voice. The service looks for a voice that fits whenever it changes."""

    changed = Signal()

    def __init__(self, person: CharacterBridge) -> None:
        super().__init__(person)
        self._person = person
        self._who = ""
        self._opened = ""
        self._searches: Counter[str] = Counter()
        self._outcome = Outcome.NONE
        self._attributes = Rows(_FIELDS, key="attribute", parent=self)
        person.changed.connect(self._renew)

    def look_at(self, attribute: str) -> None:
        """Open an attribute when the panel turns to somebody."""
        if self._person.id != self._who:
            self._who, self._opened, self._outcome = self._person.id, "", Outcome.NONE
        self._opened = attribute or self._opened

    def _renew(self) -> None:
        self._attributes.show([self._row(self._person.design, name) for name in LABELS])
        self.changed.emit()

    def _row(self, design: VoiceDesign, name: Any) -> dict[str, Any]:
        known = getattr(design, name)
        value = known.value
        return {
            "attribute": name,
            "label": LABELS[name],
            "words": summary_of(design, name),
            "basis": known.basis.value,
            "reason": known.reason,
            "quotes": self._person.quotes(known.evidence),
            "value": list(value) if name == "timbre" else value,
        }

    # ---- the voice, attribute by attribute ----

    @Property(QObject, constant=True)
    def attributes(self) -> QObject:
        """Every attribute of the voice in the open stretch, and how we know it."""
        return self._attributes

    @Property(str, notify=changed)
    def opened(self) -> str:
        """The attribute that shows why it is so."""
        return self._opened

    @Slot(str)
    def toggle(self, attribute: str) -> None:
        """Open an attribute, or close it again."""
        self._opened = "" if self._opened == attribute else attribute
        self.changed.emit()

    @Property("QVariantList", constant=True)
    def genders(self) -> list[dict[str, str]]:
        """Whose voice it can be."""
        return [{"value": gender.value, "text": words} for gender, words in GENDERS.items()]

    @Property("QStringList", constant=True)
    def timbres(self) -> list[str]:
        """Words for a timbre."""
        return [timbre.value for timbre in TIMBRES]

    @Property(int, constant=True)
    def mostTimbres(self) -> int:  # noqa: N802
        """How many of them make sense together."""
        return MAX_TIMBRES

    @Slot(str, result="QVariantList")
    def accentsFor(self, current: str) -> list[dict[str, str]]:  # noqa: N802
        """Return the accents to choose from."""
        return [{"value": tag, "text": words} for tag, words in accents(current)]

    @Slot(str, result="QVariantMap")
    def scaleOf(self, attribute: str) -> dict[str, Any]:  # noqa: N802
        """Return ``least``, ``most``, ``step``, ``low``, ``high`` of an amount."""
        scale = SCALES[attribute]._asdict()
        return {name: value for name, value in scale.items() if name != "words"}

    @Slot(str, float, result=str)
    def amount(self, attribute: str, value: float) -> str:
        """Say an amount in words, while the slider is moving."""
        return SCALES[attribute].words(value)

    @Slot(str, "QVariant")
    def setAttribute(self, attribute: str, value: Any) -> None:  # noqa: N802
        """Decide an attribute."""
        self._save(set_attribute(self._person.phase, attribute, value))

    @Slot(str)
    def toggleTimbre(self, word: str) -> None:  # noqa: N802
        """Add a word to the timbre, or take it away."""
        before = self._person.design.timbre.value
        self.setAttribute("timbre", toggled(before, Timbre(word)))

    @Property(str, notify=changed)
    def description(self) -> str:
        """The voice in the words of a casting director."""
        return self._person.design.description

    @Slot(str)
    def describe(self, words: str) -> None:
        """Describe it differently."""
        if words.strip() != self.description:
            self._save(describe(self._person.phase, words.strip()))

    # ---- finding a voice ----

    @Property(bool, notify=changed)
    def searching(self) -> bool:
        """Whether a voice is being looked for."""
        return self._searches[self._person.id] > 0

    @Property(bool, notify=changed)
    def foundNew(self) -> bool:  # noqa: N802
        """Whether the last change of the description can be heard."""
        return self._outcome in {Outcome.NEW, Outcome.ADJUSTED} and not self.searching

    @Property(str, notify=changed)
    def searchWords(self) -> str:  # noqa: N802
        """What the voice has to do with the description."""
        if self._person.locked:
            return (
                "This voice is locked, so it stays the same whatever the description says. "
                "Unlock it below to find another."
            )
        if self.searching:
            return "Finding a voice that fits…"
        return self._outcome.value or "Change the description, and the voice changes with it."

    @Slot()
    def recast(self) -> None:
        """Look for another voice that fits the same description, and let it be heard."""
        book, who = self._person.book.id, self._person.id

        def heard() -> None:
            if self._person.id == who:
                self._person.audition.play()

        done, refused = self._search(heard)
        self._person.send(lambda client, _: client.recast(book, who), settled=done, refused=refused)

    def _save(self, change: Change) -> None:
        done, refused = self._search()
        self._person.save(change, settled=done, refused=refused)

    def _search(
        self, then: Callable[[], None] | None = None
    ) -> tuple[Callable[[], None], Callable[[], None]]:
        """Say that a voice is being looked for. Returns what to call when that is over."""
        who, before = self._person.id, self._voice()
        self._searches[who] += 1
        self._outcome = Outcome.NONE

        def done() -> None:
            self._searches[who] -= 1
            if self._person.id == who:
                self._outcome = outcome(before, self._voice())
            self.changed.emit()
            if then:
                then()

        def refused() -> None:
            self._searches[who] -= 1
            self.changed.emit()

        return done, refused

    def _voice(self) -> EngineVoice | None:
        person = self._person
        return voice_of(person.character, person.phase, person.engine) if person.character else None
