"""The page for hearing the recording: its chapters, and the player for one of them."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.projects import ChapterInfo
from recitara.contract.wording.format import chapter_name
from recitara.desktop.bridge.audiobook import Recording, chapter_track_id
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.checks import ChecksBridge
from recitara.desktop.bridge.following import FollowingBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.navigation import Place
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.bridge.take_away import TakeAwayBridge
from recitara.desktop.model.listening import (
    SKIP_S,
    beside_rate,
    chapter_note,
    position_words,
    rate_choices,
    recorded_length,
)
from recitara.desktop.model.next_step import Section

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class ListenBridge(Bridge):
    """The chapter that is open is the one that was asked for, or that plays, or that somebody
    has heard last; and otherwise the first.
    """

    changed = Signal()
    moved = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._index: int | None = None
        self._heard: int | None = self._playing
        self._following = FollowingBridge(hub, book, self.play_from, self)
        self._checks = ChecksBridge(hub, book, self.play_from, self)
        self._take_away = TakeAwayBridge(hub, book, self)
        self._chapters = Rows(
            ("chapter", "name", "note", "current", "playing"), key="chapter", parent=self
        )
        self._needs(book.project, book.chapters)
        hub.navigation.changed.connect(self._update)
        hub.audiobook.changed.connect(self._player_changed)
        hub.loudspeaker.moved.connect(self._follow)
        self._checks.changed.connect(self.changed)

    def _update(self) -> None:
        current = self._choose()
        self._index = current.index if current else None
        self._following.turn_to(self._index)
        self._checks.turn_to(self._index)
        self._show_chapters()
        self._follow()
        super()._update()

    # ---- which chapter ----

    @property
    def _recorded(self) -> tuple[ChapterInfo, ...]:
        recording = self._recording
        return recording.chapters if recording else ()

    @property
    def _recording(self) -> Recording | None:
        project, chapters = self.book.project.value, self.book.chapters.value
        return Recording.of(project, chapters) if project and chapters is not None else None

    @property
    def _playing(self) -> int | None:
        """The chapter of this book that plays or has paused."""
        audiobook = self.hub.audiobook
        ours = audiobook.recording is not None and audiobook.recording.book == self.book.id
        return audiobook.index if ours and audiobook.on else None

    def _choose(self) -> ChapterInfo | None:
        recorded = {chapter.index: chapter for chapter in self._recorded}
        place, last = self.hub.navigation.place, self.hub.audiobook.place(self.book.id)
        here = place.book == self.book.id and place.section == Section.LISTEN
        asked = int(place.part) if here and place.part.isdecimal() else None
        # Another page is open: stay where we are.
        wanted = asked if here else self._index
        for index in (wanted, self._playing, last.chapter if last else None):
            if index in recorded:
                return recorded[index]
        return next(iter(recorded.values()), None)

    @property
    def _current(self) -> ChapterInfo | None:
        return next((c for c in self._recorded if c.index == self._index), None)

    def _player_changed(self) -> None:
        """When the player goes on to the next chapter, so does the page."""
        before, self._heard = self._heard, self._playing
        moved_on = None not in {before, self._heard} and before != self._heard
        if moved_on and before == self._index:
            place = Place("book", self.book.id, Section.LISTEN, str(self._heard))
            if self.hub.navigation.place[:3] == place[:3]:
                self.hub.navigation.go(place, instead=True)
            else:
                self._index = self._heard
        self._update()

    def _show_chapters(self) -> None:
        self._chapters.show(
            [
                {
                    "chapter": chapter.index,
                    "name": chapter_name(chapter.title, chapter.index),
                    "note": chapter_note(chapter),
                    "current": chapter.index == self._index,
                    "playing": chapter.index == self._playing,
                }
                for chapter in self._recorded
            ]
        )

    @Property(bool, notify=changed)
    def silent(self) -> bool:
        """Whether nothing is recorded yet."""
        return not self._recorded

    @Property(QObject, constant=True)
    def chapters(self) -> QObject:
        """What can be heard: ``chapter``, ``name``, ``note``, ``current``, ``playing``."""
        return self._chapters

    @Property("QVariantList", notify=changed)
    def choices(self) -> list[dict[str, Any]]:
        """The same for a ``Select``, where there is no room for a list."""
        return [
            {"value": row["chapter"], "text": row["name"], "hint": row["note"]}
            for row in self._chapters.rows
        ]

    @Property(int, notify=changed)
    def chapter(self) -> int:
        """Index of the open one, or -1."""
        return -1 if self._index is None else self._index

    @Property(str, notify=changed)
    def recordedLength(self) -> str:  # noqa: N802
        """How long all of it is."""
        return recorded_length(self._recorded)

    @Slot(int)
    def open(self, chapter: int) -> None:
        """Turn to a chapter. If one is playing, this one plays instead."""
        playing = self._playing is not None and self.hub.loudspeaker.state == "playing"
        self.hub.navigation.openPart(Section.LISTEN, str(chapter))
        if playing and chapter != self._playing:
            self.play()

    @Slot(int)
    def hear(self, chapter: int) -> None:
        """Turn to a chapter and play it."""
        self.hub.navigation.openPart(Section.LISTEN, str(chapter))
        self.play()

    @Property(bool, notify=changed)
    def hasPrevious(self) -> bool:  # noqa: N802
        """Whether there is a chapter before this one."""
        return self._beside(-1) is not None

    @Property(bool, notify=changed)
    def hasNext(self) -> bool:  # noqa: N802
        """Whether there is one after it."""
        return self._beside(1) is not None

    def _beside(self, step: int) -> ChapterInfo | None:
        recording = self._recording
        return (
            recording.beside(self._index, step) if recording and self._index is not None else None
        )

    @Slot(int)
    def go(self, step: int) -> None:
        """Go one chapter on, or back."""
        beside = self._beside(step)
        if beside:
            self.open(beside.index)

    # ---- the parts of the page ----

    @Property(FollowingBridge, constant=True)
    def following(self) -> QObject:
        """The text that follows what is heard."""
        return self._following

    @Property(ChecksBridge, constant=True)
    def checks(self) -> QObject:
        """The lines that deserve attention."""
        return self._checks

    @Property(TakeAwayBridge, constant=True)
    def takeAway(self) -> QObject:  # noqa: N802
        """The finished files."""
        return self._take_away

    # ---- the player ----

    @property
    def _mine(self) -> bool:
        """Whether the loudspeaker plays the open chapter, or has paused it."""
        track = self.hub.loudspeaker.track
        return self._index is not None and track == chapter_track_id(self.book.id, self._index)

    @Property(str, notify=changed)
    def name(self) -> str:
        """Name of the open chapter."""
        current = self._current
        return chapter_name(current.title, current.index) if current else ""

    @Property(str, notify=changed)
    def state(self) -> str:
        """``idle``, ``loading``, ``playing`` or ``paused``."""
        return self.hub.loudspeaker.state if self._mine else "idle"

    @Property(float, notify=moved)
    def position(self) -> float:
        """Seconds since the beginning of the chapter, or where it would go on."""
        if self._mine:
            return self.hub.loudspeaker.position
        current = self._current
        return self.hub.audiobook.start_of(self.book.id, current) if current else 0.0

    @Property(float, notify=moved)
    def duration(self) -> float:
        """How long the chapter is, in seconds."""
        current = self._current
        known = current.duration_s if current else None
        return (self.hub.loudspeaker.duration if self._mine else 0.0) or known or 1.0

    @Slot(float, result=str)
    def clock(self, position: float) -> str:
        """Return "0:19 of 9:50" for a moment, such as the one below the mouse."""
        return position_words(position, self.duration)

    @Property("QVariantList", notify=changed)
    def flags(self) -> list[float]:
        """The moments of the lines that deserve attention."""
        return self._checks.moments

    @Property(bool, notify=changed)
    def outdated(self) -> bool:
        """Whether there is a newer recording than the one that can be heard."""
        current = self._current
        version = str(current.duration_s) if current else ""
        return self._mine and self.hub.loudspeaker.version != version

    def _follow(self) -> None:
        heard = self._mine and not self.outdated
        self._following.hear(self.hub.loudspeaker.position if heard else None)
        self.moved.emit()

    @Slot()
    def playOrPause(self) -> None:  # noqa: N802
        """Pause, play on, or begin where somebody has stopped."""
        if self._mine:
            self.hub.loudspeaker.playOrPause()
        else:
            self.play()

    @Slot()
    def play(self) -> None:
        """Play the open chapter, in its newest recording."""
        recording = self._recording
        if recording and self._index is not None:
            at = self.hub.loudspeaker.position if self._mine else None
            self.hub.audiobook.play(recording, self._index, at)

    @Slot(float)
    def seek(self, seconds: float) -> None:
        """Go to a moment. The chapter starts there if it does not play yet."""
        if self._mine and not self.outdated:
            self.hub.loudspeaker.seek(seconds)
        else:
            self.play_from(seconds)

    def play_from(self, seconds: float) -> None:
        """Play from a moment on, whether it is playing or not."""
        recording, speaker = self._recording, self.hub.loudspeaker
        if self._mine and not self.outdated and speaker.state in {"playing", "paused"}:
            speaker.seek(seconds)
            if speaker.state == "paused":
                speaker.playOrPause()
        elif recording and self._index is not None:
            self.hub.audiobook.play(recording, self._index, seconds)

    @Slot(int)
    def skip(self, direction: int) -> None:
        """Go ten seconds on, or back."""
        if self._mine:
            self.hub.loudspeaker.skip(direction * SKIP_S)

    @Property("QVariantList", notify=changed)
    def rates(self) -> list[dict[str, Any]]:
        """How fast it can play."""
        return rate_choices(self.hub.loudspeaker.rate)

    @Slot(int)
    def changeRate(self, step: int) -> None:  # noqa: N802
        """Play a little faster, or slower."""
        self.hub.loudspeaker.setRate(beside_rate(self.hub.loudspeaker.rate, step))
