"""The one note in the margin that is open for writing."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.requests import SegmentPatch
from recitara.contract.wording.format import capitalise
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model import delivery as says
from recitara.desktop.model.attribution import needs_check
from recitara.desktop.model.script_notes import (
    NEWCOMER,
    NoteKind,
    OpenNote,
    background_words,
    name_of,
    place_words,
    scene_of,
    sounds_in,
    speakers_for,
)
from recitara.desktop.model.typeset import typeset
from recitara.domain.delivery import Delivery
from recitara.domain.script import Scene, Segment, SoundCue

if TYPE_CHECKING:
    from recitara.desktop.bridge.script import ScriptBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


def _options(words: dict[Any, str]) -> list[dict[str, str]]:
    return [{"value": key.value, "text": capitalise(word)} for key, word in words.items()]


@QmlElement
@QmlUncreatable("The bridge of the script has it.")
class ScriptNote(QObject):
    """What stands in the open note, and what can be changed in it."""

    changed = Signal()

    def __init__(self, page: ScriptBridge) -> None:
        super().__init__(page)
        self._page = page
        self._open: OpenNote | None = None

    @property
    def open(self) -> OpenNote | None:
        """Which note is open."""
        return self._open

    def show(self, note: OpenNote | None) -> None:
        """Open a note, or close the one that is open."""
        if note != self._open:
            self._open = note
            self.changed.emit()

    def refresh(self) -> None:
        """The script has changed; close a note whose subject is gone."""
        if self._open and not (self.segment or self.scene or self.cue):
            self._open = None
        self.changed.emit()

    # ---- what it is about ----

    @property
    def segment(self) -> Segment | None:
        """The line it is about, or to which a new sound will belong."""
        if self._open and self._open.kind in {NoteKind.LINE, NoteKind.NEW}:
            return self._page.view.segment(self._open.id)
        return None

    @property
    def scene(self) -> Scene | None:
        """The scene it is about."""
        script, note = self._page.view.script, self._open
        if script is None or note is None or note.kind is not NoteKind.SCENE:
            return None
        return next((scene for scene in script.scenes if scene.id == note.id), None)

    @property
    def cue(self) -> SoundCue | None:
        """The sound it is about."""
        script, note = self._page.view.script, self._open
        if script is None or note is None or note.kind is not NoteKind.CUE:
            return None
        return next((cue for cue in script.cues if cue.id == note.id), None)

    @Property(str, notify=changed)
    def kind(self) -> str:
        """``line``, ``scene``, ``cue``, ``new``, or nothing while no note is open."""
        return self._open.kind.value if self._open else ""

    @Property(str, notify=changed)
    def key(self) -> str:
        """Tells one note from another."""
        return f"{self._open.kind.value} {self._open.id} {self._open.words}" if self._open else ""

    @Property(float, notify=changed)
    def top(self) -> float:
        """The height of the line it belongs to."""
        return self._page.view.top_of(self._open) if self._open else 0.0

    # ---- a line ----

    @Property("QVariantMap", notify=changed)
    def line(self) -> dict[str, Any]:
        """Who says the line, how, and why we think so."""
        segment, script, cast = self.segment, self._page.view.script, self._page.view.cast
        if segment is None or script is None or cast is None:
            return {}
        how, name = segment.delivery, name_of(cast, segment.speaker)
        known = cast.get(segment.speaker) is not None
        scene = scene_of(script, segment)
        return {
            "id": segment.id,
            "unsure": needs_check(segment),
            "yes": f"Yes, {name}" if known else "Yes, that is right",
            "speaker": segment.speaker,
            "name": name if known else "",
            "speakers": [
                {"value": value, "text": text}
                for value, text in speakers_for(cast, script, segment)
            ],
            "speakerBasis": segment.speaker_basis.value,
            "emotion": how.emotion.value,
            "loudness": how.loudness.value,
            "intensity": how.intensity,
            "pace": how.pace,
            "states": [
                {"value": value.value, "text": word, "on": value in how.vocalisations}
                for value, word in says.VOCALISATIONS.items()
            ],
            "note": how.note,
            "basis": how.basis.value,
            "quotes": [
                {
                    "text": typeset(e.quote),
                    "place": place_words(e, self._page.view.title_of(e.span.chapter)),
                    "chapter": e.span.chapter,
                    "start": e.span.start,
                }
                for e in how.evidence
            ],
            "scene": {"id": scene.id, "words": background_words(scene)} if scene else {},
            "sounds": [
                {"id": cue.id, "words": capitalise(cue.sound)} for cue in sounds_in(script, segment)
            ],
        }

    @Property("QVariantList", constant=True)
    def emotions(self) -> list[dict[str, str]]:
        """Every mood a line can be said in."""
        return _options(says.EMOTIONS)

    @Property("QVariantList", constant=True)
    def loudnesses(self) -> list[dict[str, str]]:
        """How loud a line can be said."""
        return _options(says.LOUDNESS)

    @Slot(str)
    def setSpeaker(self, speaker: str) -> None:  # noqa: N802
        """Give the line to somebody else, or ask who it is if they are not in the cast."""
        if self.segment and speaker == NEWCOMER:
            self._page.ask_who(self.segment)
        elif self.segment:
            self._page.edits.change_segment(self.segment, SegmentPatch(speaker=speaker))

    @Slot(str, "QVariant")
    def direct(self, what: str, value: object) -> None:
        """Change how the line is said: one of the fields of ``Delivery``."""
        segment = self.segment
        if segment is None or getattr(segment.delivery, what) == value:
            return
        asked = Delivery.model_validate({**segment.delivery.model_dump(), what: value})
        self._page.edits.change_segment(segment, SegmentPatch(delivery=asked))

    @Slot(str, bool)
    def setState(self, state: str, on: bool) -> None:  # noqa: N802
        """Let it be heard that they are out of breath, for instance."""
        if self.segment:
            now = [v.value for v in self.segment.delivery.vocalisations]
            wanted = [*now, state] if on else [v for v in now if v != state]
            self.direct("vocalisations", tuple(wanted))

    @Slot(float, result=str)
    def paceWords(self, pace: float) -> str:  # noqa: N802
        """Say a pace in words."""
        return says.pace_words(pace)

    @Slot(float, result=str)
    def strengthWords(self, intensity: float) -> str:  # noqa: N802
        """Say the strength of a mood in words."""
        return says.strength_words(intensity)
