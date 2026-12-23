"""Changes to a book, against the real service: the way ``docs/window.md`` tells pages to do it."""

from sampled import SampledWindow, wait_until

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
        part=character,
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


def test_a_change_based_on_an_old_version_is_not_forced_on_somebody_else(window) -> None:
    book = opened(window, "cast")
    theirs = book.cast.value.get("sir-simon").model_copy(update={"summary": "Theirs."})
    # Before the news of it can reach the window.
    window.served.client.replace_character(GHOST, theirs)
    summarise(window, book, "sir-simon", "Ours.")
    wait_until(lambda: window.hub.notices.rows.rows, "the explanation")
    assert window.hub.notices.rows.rows[0]["text"] == CHANGED_ELSEWHERE
    wait_until(lambda: book.cast.value.get("sir-simon").summary == "Theirs.", "the latest version")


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
