"""Changes to a book, against the real service: the way ``docs/window.md`` tells pages to do it."""

import time
from collections.abc import Callable

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from sampled import SampledWindow, wait_until

from recitara.client import Client
from recitara.contract.errors import InvalidChangeError
from recitara.contract.requests import SegmentPatch
from recitara.desktop.bridge.document import CHANGED_ELSEWHERE
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.model.script_changes import change_line

GHOST = "the-canterville-ghost"


def opened(sample: SampledWindow, page: str) -> OpenBook:
    sample.show(page, GHOST)
    book: OpenBook = sample.recitara.bridge.book.book
    wait_until(lambda: book.cast.value, "the cast")
    return book


def summarise(sample: SampledWindow, book: OpenBook, character: str, words: str) -> None:
    changed = book.cast.value.get(character).model_copy(update={"summary": words})
    book.cast.change(
        lambda client, version: client.replace_character(book.id, changed, based_on=version),
        expect=lambda cast: cast.replace(changed),
        settle=lambda cast, answer: cast.replace(answer),
        refused=sample.hub.notices.problem,
        part=lambda cast: cast.get(character),
    )


def test_quick_changes_to_several_people_all_arrive(window) -> None:
    book = opened(window, "cast")
    summarise(window, book, "sir-simon", "Tired.")
    summarise(window, book, "virginia-otis", "Kind.")
    summarise(window, book, "sir-simon", "Very tired.")
    assert book.cast.value.get("sir-simon").summary == "Very tired."
    wait_until(lambda: not window.hub.link.busy, "the answers")
    window.settle()
    stored = window.served.client.cast(GHOST).value
    assert stored.get("sir-simon").summary == "Very tired."
    assert stored.get("virginia-otis").summary == "Kind."
    assert book.cast.value == stored
    assert not window.hub.notices.rows.rows


def describe(sample: SampledWindow, words: str) -> None:
    """Type into the description of a voice, and stay there."""
    sample.show("cast", GHOST, "sir-simon")
    sample.click(sample.item("Disclosure", label="The voice in words"))
    field = sample.item("TextArea", label="What a casting director would write")
    sample.click(field)
    sample.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    sample.type(words)
    assert field.property("text") == words


def pressing(key: Qt.Key, modifier: Qt.KeyboardModifier) -> Callable[[SampledWindow], None]:
    return lambda sample: sample.press(key, modifier)


@pytest.mark.parametrize(
    "leave",
    [
        pytest.param(pressing(Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier), id="quitting"),
        pytest.param(pressing(Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier), id="the shelf"),
        pytest.param(pressing(Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier), id="going back"),
        pytest.param(lambda sample: sample.click(sample.items("CastEntry")[3]), id="another voice"),
    ],
)
def test_words_in_a_field_are_kept_however_somebody_leaves_it(
    open_window, monkeypatch, leave
) -> None:
    monkeypatch.setattr(QApplication, "quit", lambda *_: None)
    window = open_window()
    opened(window, "cast")
    before = window.served.client.cast(GHOST).value
    describe(window, "Hoarse.")
    leave(window)
    after = window.served.client.cast(GHOST).value
    changed = [c.id for c in after.characters if c != before.get(c.id)]
    assert changed == ["sir-simon"]
    assert "Hoarse." in after.get("sir-simon").model_dump_json()


def test_leaving_waits_for_changes_that_are_still_on_their_way(open_window, monkeypatch) -> None:
    monkeypatch.setattr(QApplication, "quit", lambda *_: None)
    window = open_window()
    window.recitara.keeper.leaving.connect(window.hub.link.close)
    book = opened(window, "cast")
    for words in ("Tired.", "Kind.", "Very tired."):
        summarise(window, book, "sir-simon", words)
    window.recitara.keeper.leave()
    wait_until(lambda: window.hub.link._closed, "the end")
    assert window.served.client.cast(GHOST).value.get("sir-simon").summary == "Very tired."


def test_a_service_that_does_not_answer_does_not_keep_anybody(open_window, monkeypatch) -> None:
    left: list[bool] = []
    monkeypatch.setattr(QApplication, "quit", lambda *_: left.append(True))
    monkeypatch.setattr("recitara.desktop.window._LAST_CHANGES_MS", 50)
    window = open_window()
    book = opened(window, "cast")
    window.hub.link.ask(lambda _: time.sleep(1), lane=f"change {GHOST} cast")
    summarise(window, book, "sir-simon", "Never heard.")
    window.recitara.keeper.leave()
    assert not left
    wait_until(lambda: left, "the end")


def test_a_refusal_is_told_although_the_book_is_closed_by_then(window, monkeypatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        time.sleep(0.3)
        raise InvalidChangeError("That cannot be.")

    monkeypatch.setattr(Client, "replace_character", refuse)
    book = opened(window, "cast")
    summarise(window, book, "sir-simon", "Tired.")
    window.hub.navigation.openLibrary()
    wait_until(lambda: window.hub.notices.rows.rows, "the refusal")
    assert window.hub.notices.rows.rows[0]["text"] == "That cannot be."


def test_a_change_based_on_an_old_version_is_not_forced_on_somebody_else(window) -> None:
    book = opened(window, "cast")
    theirs = book.cast.value.get("sir-simon").model_copy(update={"summary": "Theirs."})
    # Before the news of it can reach the window.
    window.served.client.replace_character(GHOST, theirs)
    summarise(window, book, "sir-simon", "Ours.")
    wait_until(lambda: window.hub.notices.rows.rows, "the explanation")
    assert window.hub.notices.rows.rows[0]["text"] == CHANGED_ELSEWHERE
    wait_until(lambda: book.cast.value.get("sir-simon").summary == "Theirs.", "the latest version")


def test_nothing_is_overwritten_right_after_a_change_of_our_own(window) -> None:
    book = opened(window, "cast")
    window.hub.link.news.disconnect(book._hear)  # As in the second before the news comes.
    summarise(window, book, "hiram-otis", "Practical.")
    wait_until(lambda: not window.hub.link.busy, "the answer")
    theirs = book.cast.value.get("virginia-otis").model_copy(update={"summary": "Theirs."})
    window.served.client.replace_character(GHOST, theirs)
    summarise(window, book, "sir-simon", "Tired.")  # Whom nobody else has touched.
    summarise(window, book, "virginia-otis", "Ours.")
    wait_until(lambda: window.hub.notices.rows.rows, "the explanation")
    assert [row["text"] for row in window.hub.notices.rows.rows] == [CHANGED_ELSEWHERE]
    wait_until(lambda: book.cast.value.get("virginia-otis").summary == "Theirs.", "their version")
    stored = window.served.client.cast(GHOST).value
    said = [stored.get(c).summary for c in ("hiram-otis", "sir-simon", "virginia-otis")]
    assert said == ["Practical.", "Tired.", "Theirs."]


def test_the_teller_does_not_bring_back_an_old_cast_either(window) -> None:
    book = opened(window, "cast")
    window.hub.link.news.disconnect(book._hear)
    summarise(window, book, "hiram-otis", "Practical.")
    wait_until(lambda: not window.hub.link.busy, "the answer")
    page = window.recitara.bridge.book.cast
    page.setTeller("virginia-otis")
    wait_until(lambda: not window.hub.link.busy, "the answer")
    assert window.served.client.cast(GHOST).value.narrator_is == "virginia-otis"
    assert not window.hub.notices.rows.rows, "nobody else has changed anything"
    summarise(window, book, "hiram-otis", "Practical, and loud.")
    wait_until(lambda: not window.hub.link.busy, "the answer")
    theirs = book.cast.value.get("sir-simon").model_copy(update={"summary": "Theirs."})
    window.served.client.replace_character(GHOST, theirs)
    page.setTeller("")
    wait_until(lambda: window.hub.notices.rows.rows, "the explanation")
    stored = window.served.client.cast(GHOST).value
    assert (stored.narrator_is, stored.get("sir-simon").summary) == ("virginia-otis", "Theirs.")


def test_a_line_changes_hands_and_the_spine_counts_anew(window) -> None:
    book = opened(window, "script")
    script = book.script(0)
    script.want()
    wait_until(lambda: script.value, "the script")
    doubtful = next(s for s in script.value.segments if s.speaker_confidence < 0.6)
    patch = SegmentPatch(speaker="sir-simon")
    change = change_line(doubtful, patch)
    script.change(
        lambda client, version: client.update_segment(
            GHOST, 0, doubtful.id, patch, based_on=version
        ),
        expect=change.expect,
        settle=change.settle,
        refused=window.hub.notices.problem,
    )
    line = next(s for s in script.value.segments if s.id == doubtful.id)
    assert (line.speaker, line.speaker_basis) == ("sir-simon", "user")
    before = sum(c.lines_to_check for c in book.chapters.value)
    wait_until(
        lambda: sum(c.lines_to_check for c in book.chapters.value) == before - 1, "the new count"
    )
