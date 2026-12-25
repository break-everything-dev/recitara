"""Some chapters instead of the whole book, and the whole book once more."""

import pytest
from PySide6.QtCore import Qt
from sampled import SampledWindow, wait_until

from recitara.contract.jobs import JobKind, JobState

GHOST = "the-canterville-ghost"
WORLDS = "the-strange-case-of-dr-jekyll-and-mr-hyde"


@pytest.fixture
def make(window: SampledWindow) -> SampledWindow:
    """The Make page of a book of which two chapters are recorded."""
    window.show("make", GHOST)
    return window


def finished(sample: SampledWindow, book: str):
    """Wait for the work on a book, and return what came of it."""
    wait_until(lambda: sample.hub.jobs.latest(book), "the work")
    wait_until(lambda: sample.hub.jobs.latest(book).finished, "its end", patience=90)
    done = sample.hub.jobs.latest(book)
    assert done.state is JobState.SUCCEEDED, done.error
    sample.settle()
    return done.result


def test_one_click_makes_the_first_chapter_to_hear_how_it_sounds(window) -> None:
    window.show("make", WORLDS)
    window.click(window.item("Button", text="Try the first chapter"))
    made = finished(window, WORLDS)
    assert made.analysed.chapters == made.rendered.recorded == (0,)
    wait_until(lambda: "1 of 10 recorded" in window.words(), "the news")
    assert not window.items("Button", text="Try the first chapter")
    assert window.items("Button", text="Finish the audiobook")
    window.show("library")
    assert "1 of 10 chapters recorded" in window.words()
    # What was read can be corrected before the rest follows.
    window.show("script", WORLDS)
    assert not window.recitara.bridge.book.script.blank
    assert "1 of 10 read" in window.words() or "to check" in window.words()
    window.show("text", WORLDS)
    assert "1 of 10 chapters has been read so far." in window.words()


def test_chapters_are_ticked_or_written_as_ranges(make) -> None:
    make.click(make.item("Button", text="Choose chapters…"))
    assert make.item("Button", text="Make this chapter")
    typed = make.item("TextField", label="Chapters")
    assert typed.property("text") == "3"
    make.click(make.item("QQuickTextField", inside=typed))
    make.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    make.type("4-5, ")
    ticks = [box.property("on") for box in make.items("CheckBox") if box.property("label")]
    assert make.recitara.bridge.book.make.partly.some.button == "Make these 2 chapters"
    make.type("99")
    make.press(Qt.Key.Key_Return)
    assert "There is no chapter 99 in this audiobook." in make.words()
    assert any(ticks)
    make.click(make.item("CheckBox", text="7. Chapter VII"))
    assert typed.property("text") == "4-5, 7"
    make.click(make.item("Button", text="Make these 3 chapters"))
    made = finished(make, GHOST)
    assert (made.analysed, made.rendered.recorded) == (None, (3, 4, 6))
    assert "4 of 7 recorded" not in make.words()
    assert "5 of 7 recorded" in make.words()


def test_a_finished_chapter_is_recorded_again_only_if_somebody_wants_it(make) -> None:
    make.click(make.item("Button", text="Choose chapters…"))
    some = make.recitara.bridge.book.make.partly.some
    some.settle("1")
    make.settle()
    assert "1 chapter is recorded already. Only the files are written." in make.words()
    make.click(make.item("Switch", label="Record again what is finished"))
    make.click(make.item("Button", text="Record this chapter again"))
    assert finished(make, GHOST).rendered.recorded == (0,)


def test_the_whole_book_is_recorded_again_after_a_question(make, monkeypatch) -> None:
    make.click(make.item("Button", text="Record it all again…"))
    assert "7 chapters, about 42 min of audio, are spoken from the beginning" in make.words()
    make.click(make.item("Button", text="Record it all again"))
    assert finished(make, GHOST).rendered.recorded == tuple(range(7))
    assert "The files are ready." in make.words()


def test_a_reading_can_be_limited_to_chapters_on_both_pages(window) -> None:
    window.show("text", WORLDS)
    window.click(window.item("Button", text="Read only some chapters…"))
    assert not window.items("Button", text="Only read them")
    window.click(window.item("Button", text="Read this chapter"))
    assert finished(window, WORLDS).chapters == (0,)
    window.show("make", WORLDS)
    window.click(window.item("Button", text="Choose chapters…"))
    window.recitara.bridge.book.make.partly.some.settle("2-3")
    window.settle()
    window.click(window.item("Button", text="Only read them"))
    assert finished(window, WORLDS).chapters == (1, 2)
    assert window.hub.jobs.latest(WORLDS).kind is JobKind.ANALYSE
