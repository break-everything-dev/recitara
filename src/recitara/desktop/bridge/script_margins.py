"""What stands beside the text of the script, each at the height of its line."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QFont
from PySide6.QtQml import QmlElement

from recitara.contract.wording.format import capitalise
from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.prose import ProseText
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.margin import MarginNote, stack_notes
from recitara.desktop.model.script_notes import NameNote, NoteKind, names_beside, scene_anchor
from recitara.desktop.model.sounds import describe_atmosphere, level_note
from recitara.desktop.model.voice_colour import VoiceColours
from recitara.desktop.press.measure import TITLE_FAMILY, lines_needed
from recitara.domain.script import Ambience, ChapterScript, SoundCue

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_NAME_STEP, _NAME_GAP = 18, 2
_NOTE_GAP = 12
_SIGN_STEP = 34
"""From one sign to the next, where there is no room for whole notes."""
_AHEAD = 300
_NAME_FIELDS = ("line", "at", "name", "how", "unsure", "hue")
_NOTE_FIELDS = ("subject", "kind", "at", "signAt", "title", "about", "sounds", "label")


@QmlElement
@QmlUncreatable("The bridge of the script has them.")
class ScriptMargins(QObject):
    """The names on the left, and scenes and sounds on the right.

    A chapter may have hundreds of them, so QML only makes those in view. That is why their
    height is worked out here first; a note that turns out higher or lower says so.
    """

    changed = Signal()

    def __init__(
        self, text: ProseText, appearance: Appearance, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._appearance, self._scale = appearance, 1.0
        self._script: ChapterScript | None = None
        self._names_width, self._notes_width = 136, 288
        self._names: list[tuple[NameNote, int]] = []
        self._name_tops: dict[str, float] = {}
        self._notes: list[dict[str, Any]] = []
        self._heights: dict[str, float] = {}
        self._lines: dict[str, int] = {}
        self._later = QTimer(self, singleShot=True, interval=0)
        self._later.timeout.connect(self._place_notes)
        self._view, self._looked = (0.0, 0.0), -1e9
        self._end = 0.0
        self._name_rows = Rows(_NAME_FIELDS, key="line", parent=self)
        self._note_rows = Rows(_NOTE_FIELDS, key="subject", parent=self)
        text.laid.connect(self._place)

    @Property(QObject, constant=True)
    def names(self) -> QObject:
        """Who speaks, and how."""
        return self._name_rows

    @Property(QObject, constant=True)
    def notes(self) -> QObject:
        """Scenes and sounds."""
        return self._note_rows

    @Property(float, notify=changed)
    def end(self) -> float:
        """Where the last note ends, which may be below the text."""
        return self._end

    def show(
        self, script: ChapterScript, colours: VoiceColours, name: Callable[[str], str]
    ) -> None:
        """Write the notes for a script."""
        self._script = script
        self._names = [
            (note, colours[note.speaker].hue if note.speaker in colours else -1)
            for note in names_beside(script, colours, name)
        ]
        scenes = [
            {
                "subject": scene.id,
                "kind": NoteKind.SCENE.value,
                "anchor": scene_anchor(script, scene),
                "title": scene.setting or "A new scene",
                "about": describe_atmosphere(scene),
                "sounds": [_sound(bed, loop=True) for bed in scene.ambience],
                "label": f"Change the scene: {scene.setting or 'no place given'}",
            }
            for scene in script.scenes
        ]
        cues = [
            {
                "subject": cue.id,
                "kind": NoteKind.CUE.value,
                "anchor": cue.id,
                "title": "",
                "about": "",
                "sounds": [_sound(cue, loop=False)],
                "label": f"Change the sound: {cue.sound}",
            }
            for cue in script.cues
        ]
        self._notes = scenes + cues
        self._place()

    @Slot(int, int)
    def fit(self, names: int, notes: int) -> None:
        """Say how wide the margins are."""
        if (names, notes) != (self._names_width, self._notes_width):
            self._names_width, self._notes_width = names, notes
            self._heights.clear()
            self._place()

    @Slot(float, float)
    def look(self, top: float, height: float) -> None:
        """Say what part of the page can be seen."""
        self._view = (top, height)
        if abs(top - self._looked) > _AHEAD / 3:
            self._refresh()

    @Slot(str, float)
    def measured(self, note: str, height: float) -> None:
        """Take note of how high a note has become."""
        if height > 0 and abs(self._heights.get(note, 0) - height) >= 1:
            self._heights[note] = height
            # Several notes come into view together, each with a word to say.
            self._later.start()

    def _place(self) -> None:
        """Find a place for everything: another script, other letters, or other lines."""
        if self._script is None or self._text.page is None:
            return
        if self._scale != self._appearance.textScale:
            self._scale = self._appearance.textScale
            self._heights.clear()
        page, segments = self._text.page, self._script.segments
        self._lines = {segment.id: page.top_of(segment.start) for segment in segments}
        self._lines |= {cue.id: page.top_of(cue.at) for cue in self._script.cues}
        self._name_tops = stack_notes(
            (
                MarginNote(note.line, self._lines[note.line], self._name_height(note))
                for note, _ in self._names
            ),
            _NAME_GAP,
        )
        self._place_notes()

    def _place_notes(self) -> None:
        anchored = [note for note in self._notes if note["anchor"] in self._lines]
        tops = {note["subject"]: self._lines[note["anchor"]] for note in anchored}
        for note in anchored:
            if note["subject"] not in self._heights:
                self._heights[note["subject"]] = self._estimate(note)
        places = stack_notes(
            (MarginNote(key, top, self._heights[key]) for key, top in tops.items()), _NOTE_GAP
        )
        signs = stack_notes((MarginNote(key, top, _SIGN_STEP) for key, top in tops.items()), 0)
        for note in self._notes:
            key = note["subject"]
            note["at"], note["signAt"] = places.get(key, 0.0), signs.get(key, 0.0)
        self._end = max((places[key] + self._heights[key] for key in places), default=0.0)
        self._refresh()
        self.changed.emit()

    def _name_height(self, note: NameNote) -> int:
        words = f"{note.name} ?" if note.unsure else note.name
        size = self._sized(14)
        lines = lines_needed(words, self._names_width, size, weight=QFont.Weight.Bold)
        lines += lines_needed(note.how, self._names_width, size)
        return 5 + lines * self._sized(_NAME_STEP)

    def _sized(self, pixels: int) -> int:
        return round(pixels * self._scale)

    def _estimate(self, note: dict[str, Any]) -> float:
        """Guess how high a note will be; it will say so itself once it is there."""
        width, size, step = self._notes_width - 16, self._sized(14), self._sized(20)
        title = lines_needed(
            note["title"],
            width - 20,
            self._sized(16),
            weight=QFont.Weight.DemiBold,
            family=TITLE_FAMILY,
        )
        height = self._sized(21) * title + step * lines_needed(note["about"], width, size)
        for sound in note["sounds"]:
            lines = 1 + bool(sound["level"]) + lines_needed(sound["name"], width - 64, size)
            lines += lines_needed(sound["reason"], width - 44, size)
            height += 12 * bool(title) + step * lines
        return height

    def _refresh(self) -> None:
        self._looked = self._view[0]
        top, bottom = self._view[0] - _AHEAD, sum(self._view) + _AHEAD

        def seen(place: float) -> bool:
            return top - _AHEAD <= place <= bottom

        self._name_rows.show(
            [
                {
                    "line": note.line,
                    "at": self._name_tops[note.line],
                    "name": note.name,
                    "how": note.how,
                    "unsure": note.unsure,
                    "hue": hue,
                }
                for note, hue in self._names
                if seen(self._name_tops.get(note.line, -1e9))
            ]
        )
        self._note_rows.show(
            [
                {name: note[name] for name in _NOTE_FIELDS}
                for note in sorted(self._notes, key=lambda n: n.get("at", 0))
                if "at" in note and (seen(note["at"]) or seen(note["signAt"]))
            ]
        )


def _sound(sound: Ambience | SoundCue, *, loop: bool) -> dict[str, Any]:
    return {
        "sound": sound.sound,
        "name": capitalise(sound.sound),
        "level": level_note(sound.level),
        "reason": sound.reason,
        "basis": sound.basis.value,
        "loop": loop,
    }
