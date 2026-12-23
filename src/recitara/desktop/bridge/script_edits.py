"""Sends the changes to a script: at once on the page, one after the other to the service."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from recitara.contract.requests import (
    CuePatch,
    CueRequest,
    LineRef,
    NewCharacterRequest,
    ScenePatch,
    SegmentPatch,
)
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.notices import Notices
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.model import script_changes as recipes
from recitara.domain.cast import Character
from recitara.domain.script import ChapterScript, Scene, Segment, SoundCue

if TYPE_CHECKING:
    from recitara.client import Client, Versioned

A = TypeVar("A")


class ScriptEdits:
    """Every way in which a user can change a chapter of the script."""

    def __init__(self, book: OpenBook, notices: Notices, chapter: Callable[[], int]) -> None:
        self._book = book
        self._notices = notices
        self._chapter = chapter

    @property
    def _script(self) -> Document[ChapterScript]:
        return self._book.script(self._chapter())

    def _send(
        self,
        change: recipes.ScriptChange[A],
        send: Callable[[Client, str, int, str | None], A | Versioned[A]],
        settled: Callable[[A], None] | None = None,
        refused: Callable[[], None] | None = None,
    ) -> None:
        # The chapter of now, whatever is open by the time this is sent.
        book, chapter = self._book.id, self._chapter()

        def explain(problem: str) -> None:
            self._notices.problem(problem)
            if refused:
                refused()

        self._script.change(
            lambda client, version: send(client, book, chapter, version),
            expect=change.expect,
            settle=change.settle,
            refused=explain,
            settled=settled,
        )

    def change_segment(self, segment: Segment, patch: SegmentPatch) -> None:
        """Change who says a line, or how."""
        self._send(
            recipes.change_line(segment, patch),
            lambda client, book, chapter, version: client.update_segment(
                book, chapter, segment.id, patch, based_on=version
            ),
        )

    def give_to_newcomer(
        self,
        request: NewCharacterRequest,
        line: str,
        joined: Callable[[Character], None],
        refused: Callable[[str], None],
    ) -> None:
        """Let somebody new join the cast and say a line.

        In line with the other changes to the script: the next one is based on this one.
        """
        book, whole = (
            self._book,
            request.model_copy(update={"line": LineRef(chapter=self._chapter(), segment=line)}),
        )

        def settled(character: Character) -> None:
            if book.cast.known:
                book.cast.put(book.cast.known.replace(character))
            joined(character)

        change = recipes.give_to_newcomer(line)
        self._script.change(
            # The version it names is that of the character, and not of the script.
            lambda client, _: client.add_character(book.id, whole).value,
            expect=change.expect,
            settle=change.settle,
            refused=refused,
            settled=settled,
        )

    def change_scene(self, scene: Scene, patch: ScenePatch) -> None:
        """Change where a scene takes place, or what is heard behind it."""
        self._send(
            recipes.change_scene(scene, patch),
            lambda client, book, chapter, version: client.update_scene(
                book, chapter, scene.id, patch, based_on=version
            ),
        )

    def change_cue(self, cue: SoundCue, patch: CuePatch) -> None:
        """Change a sound at certain words, or how loud it is."""
        self._send(
            recipes.change_cue(cue, patch),
            lambda client, book, chapter, version: client.update_cue(
                book, chapter, cue.id, patch, based_on=version
            ),
        )

    def add_cue(
        self,
        request: CueRequest,
        settled: Callable[[SoundCue], None] | None = None,
        refused: Callable[[], None] | None = None,
    ) -> None:
        """Have a sound heard at certain words."""
        self._send(
            recipes.add_cue(),
            lambda client, book, chapter, version: client.add_cue(
                book, chapter, request, based_on=version
            ),
            settled,
            refused,
        )

    def remove_cue(self, cue: SoundCue) -> None:
        """Take a sound away, and offer to put it back."""
        book, chapter = self._book, self._chapter()

        def take_away(client: Client, version: str | None) -> Versioned[None]:
            from recitara.client import Versioned

            return Versioned(None, client.remove_cue(book.id, chapter, cue.id, based_on=version))

        change = recipes.remove_cue(cue)
        self._script.change(
            take_away, expect=change.expect, settle=change.settle, refused=self._notices.problem
        )
        request = CueRequest(at=cue.at, until=cue.until, sound=cue.sound, level=cue.level)

        def put_back() -> None:
            back = recipes.add_cue()
            book.script(chapter).change(
                lambda client, version: client.add_cue(book.id, chapter, request, based_on=version),
                expect=back.expect,
                settle=back.settle,
                refused=self._notices.problem,
            )

        self._notices.tell(f"Removed: {cue.sound}.", "Put it back", put_back)
