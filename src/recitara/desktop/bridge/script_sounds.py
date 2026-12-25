"""The sounds in the open note: one at certain words, those behind a scene, or a new one."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.downloads import SOUNDS
from recitara.contract.editing.lines import TextRange, words_of
from recitara.contract.requests import BackgroundRequest, CuePatch, CueRequest, ScenePatch
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.script_note import ScriptNote
from recitara.desktop.bridge.tracks import sound_track
from recitara.desktop.model.internet import about_hearing
from recitara.desktop.model.script_notes import NoteKind
from recitara.desktop.model.sounds import (
    ROOMS,
    SoundUse,
    describe_level,
    level_range,
    usual_level,
)
from recitara.domain.script import Ambience, Room, SoundCue
from recitara.internet import said_by_variable

if TYPE_CHECKING:
    from recitara.desktop.bridge.script import ScriptBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The bridge of the script has it.")
class ScriptSounds(QObject):
    """What is heard where the open note belongs."""

    changed = Signal()
    noteChanged = Signal()  # noqa: N815
    """Another note is open."""
    _heard = Signal(str, str)
    """From the worker that fetched a sound: the words, and what they led to."""

    def __init__(self, page: ScriptBridge, note: ScriptNote) -> None:
        super().__init__(page)
        self._page = page
        self._note = note
        self._adding = False
        self._found: dict[str, str] = {}
        self._key = ""
        note.changed.connect(self._follow)
        self._heard.connect(self._remember)
        services = page.hub.services
        for document in (services.downloads, services.config):
            document.changed.connect(self.changed)
            document.want()

    @Property("QVariantMap", notify=changed)
    def cue(self) -> dict[str, Any]:
        """A sound at certain words."""
        cue = self._note.cue
        if cue is None:
            return {}
        return {
            "id": cue.id,
            "quote": self._page.view.words(cue.at, cue.until),
            "reason": cue.reason,
            "basis": cue.basis.value,
            "sound": cue.sound,
            **self._level(cue.level, SoundUse.CUE),
        }

    @Property("QVariantMap", notify=changed)
    def scene(self) -> dict[str, Any]:
        """Where a scene takes place, and what is heard behind it."""
        scene = self._note.scene
        if scene is None:
            return {}
        many = len(scene.ambience) > 1
        return {
            "id": scene.id,
            "setting": scene.setting,
            "room": scene.room.value,
            "beds": [
                {
                    "label": f"Background sound {n + 1}" if many else "Background sound",
                    "sound": bed.sound,
                    "reason": bed.reason,
                    "basis": bed.basis.value,
                    **self._level(bed.level, SoundUse.BED),
                }
                for n, bed in enumerate(scene.ambience)
            ],
        }

    def _level(self, level: float | None, use: SoundUse) -> dict[str, Any]:
        settings = self._page.view.settings
        usual = usual_level(settings, use) if settings else 0.0
        shown = usual if level is None else level
        most, step = level_range(use, shown)
        return {
            "level": shown,
            "own": level is not None,
            "silent": level == 0,
            "most": most,
            "step": step,
            "levelWords": describe_level(shown)
            if level is not None
            else f"{describe_level(usual)}, as in the whole book",
        }

    @Property("QVariantList", constant=True)
    def rooms(self) -> list[dict[str, str]]:
        """Where voices can sound as if they were."""
        return [{"value": room.value, "text": words.choice} for room, words in ROOMS.items()]

    @Slot(float, result=str)
    def levelWords(self, level: float) -> str:  # noqa: N802
        """Say in words how loud a sound is."""
        return describe_level(level)

    @Property(bool, notify=changed)
    def silent(self) -> bool:
        """Whether sounds are switched off for the whole book."""
        settings = self._page.view.settings
        return settings is not None and not settings.soundscape.enabled

    @Slot(str)
    def setSound(self, sound: str) -> None:  # noqa: N802
        """Have something else heard at these words."""
        if self._note.cue:
            self._page.edits.change_cue(self._note.cue, CuePatch(sound=sound.strip()))

    @Slot(float)
    def setLevel(self, level: float) -> None:  # noqa: N802
        """Make the sound louder or softer than usual; below 0 means as loud as usual."""
        if self._note.cue:
            self._page.edits.change_cue(
                self._note.cue, CuePatch(level=None if level < 0 else level)
            )

    @Slot()
    def removeSound(self) -> None:  # noqa: N802
        """Take the sound away."""
        if self._note.cue:
            self._page.edits.remove_cue(self._note.cue)
            self._note.show(None)

    @Slot(str)
    def setSetting(self, setting: str) -> None:  # noqa: N802
        """Say where the scene takes place."""
        if self._note.scene and setting.strip() != self._note.scene.setting:
            self._page.edits.change_scene(self._note.scene, ScenePatch(setting=setting.strip()))

    @Slot(str)
    def setRoom(self, room: str) -> None:  # noqa: N802
        """Let the voices sound as if in another room."""
        if self._note.scene:
            self._page.edits.change_scene(self._note.scene, ScenePatch(room=Room(room)))

    def _set_beds(self, beds: Sequence[Ambience]) -> None:
        if self._note.scene:
            wanted = [BackgroundRequest(sound=bed.sound, level=bed.level) for bed in beds]
            self._page.edits.change_scene(self._note.scene, ScenePatch(ambience=wanted))

    def _change_bed(self, index: int, **changes: object) -> None:
        if self._note.scene:
            beds = list(self._note.scene.ambience)
            beds[index] = beds[index].model_copy(update=changes)
            self._set_beds(beds)

    @Slot(int, str)
    def setBed(self, index: int, sound: str) -> None:  # noqa: N802
        """Have another sound behind the scene."""
        self._change_bed(index, sound=sound.strip())

    @Slot(int, float)
    def setBedLevel(self, index: int, level: float) -> None:  # noqa: N802
        """Make it louder or softer; below 0 means as loud as usual."""
        self._change_bed(index, level=None if level < 0 else level)

    @Slot(int)
    def removeBed(self, index: int) -> None:  # noqa: N802
        """Take a background sound away."""
        if self._note.scene:
            self._set_beds([b for n, b in enumerate(self._note.scene.ambience) if n != index])

    @Slot(str)
    def addBed(self, sound: str) -> None:  # noqa: N802
        """Add a background sound."""
        if self._note.scene:
            self._set_beds([*self._note.scene.ambience, Ambience(sound=sound.strip())])

    # ---- a new sound ----

    @Property("QVariantMap", notify=changed)
    def place(self) -> dict[str, Any]:
        """Where a new sound goes: words that were marked, or a line whose words can be chosen."""
        segment, note = self._note.segment, self._note.open
        if segment is None or note is None or note.kind is not NoteKind.NEW:
            return {}
        words = note.words
        return {
            "quote": self._page.view.words(*words) if words else "",
            "start": words.start if words else -1,
            "end": words.end if words else -1,
            "words": []
            if words
            else [
                {"start": w.start, "end": w.end, "text": self._page.view.words(*w)}
                for w in words_of(
                    self._page.view.words_of_file, TextRange(segment.start, segment.end)
                )
            ],
        }

    @Slot(str, int, int)
    def addSound(self, sound: str, start: int, end: int) -> None:  # noqa: N802
        """Add a sound at certain words; without any it starts with the line."""
        segment = self._note.segment
        if segment is None:
            return
        line = TextRange(segment.start, segment.end)
        first = next(iter(words_of(self._page.view.words_of_file, line)), line)
        at = TextRange(start, end) if start >= 0 else first
        request = CueRequest(at=at.start, until=at.end, sound=sound.strip())
        here = self._note.open
        self._adding = True
        self.changed.emit()

        def added(_: SoundCue) -> None:
            self._adding = False
            self.changed.emit()
            if self._note.open == here:
                self._note.show(None)

        def refused() -> None:
            self._adding = False
            self.changed.emit()

        self._page.edits.add_cue(request, added, refused)

    @Property(bool, notify=changed)
    def adding(self) -> bool:
        """Whether a new sound is on its way."""
        return self._adding

    # ---- hearing one ----

    @Slot(str, bool)
    def hear(self, description: str, loop: bool) -> None:
        """Play the sound that some words lead to, or pause it."""
        track = sound_track(
            description, loop=loop, found=lambda words: self._heard.emit(description, words)
        )
        self._page.hub.loudspeaker.toggle(track)

    @Property(str, notify=changed)
    def mayFetch(self) -> str:  # noqa: N802
        """What hearing a sound may download, as a sentence; empty if everything is here."""
        services = self._page.hub.services
        config = services.config.value
        sounds = next((d for d in services.downloads.value or [] if d.id == SOUNDS), None)
        allowed = config is not None and config.allow_sound_download and not config.offline
        return about_hearing(sounds, allowed=allowed and not said_by_variable())

    def _follow(self) -> None:
        self.changed.emit()
        if self._key != self._note.key:
            self._key = self._note.key
            self.noteChanged.emit()

    @Property(str, notify=noteChanged)
    def note(self) -> str:
        """Tells the open note from any other."""
        return self._note.key

    def _remember(self, description: str, words: str) -> None:
        self._found = {description: words}
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def found(self) -> dict[str, str]:
        """Which recording the words led to that were tried last."""
        return self._found
