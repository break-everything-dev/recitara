"""The text page: what is read, what is not, and the first reading."""

from threading import Event

import pytest
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage
from sampled import SampledWindow, wait_until
from window_builders import START, job

from recitara.contract.jobs import JobState
from recitara.contract.projects import AnalysisRecord
from recitara.desktop.bridge.text import TextBridge
from recitara.desktop.model.text_page import promise, stopped_because, who_read
from recitara.llm.relay import RelayModel
from recitara.ports import RecitaraError

GHOST = "the-canterville-ghost"
UNREAD = "the-war-of-the-worlds"


@pytest.fixture
def ghost(window) -> SampledWindow:
    """A book that has been read."""
    window.window.resize(1440, 900)
    window.show("text", GHOST)
    return window


@pytest.fixture
def unread(window) -> SampledWindow:
    """A book that has not, with doubts about its chapters."""
    window.window.resize(1440, 900)
    window.show("text", UNREAD)
    wait_until(lambda: page(window).reading.ready, "the settings")
    window.settle()
    return window


def page(sample: SampledWindow) -> TextBridge:
    return sample.recitara.bridge.book.text


def chapters(sample: SampledWindow, book: str = GHOST):
    wait_until(lambda: not sample.hub.link.busy, "the answers")
    return sample.served.client.chapters(book)


def test_the_page_promises_every_word_and_says_how_long_that_is(ghost):
    said = ghost.words()
    assert "Every word of 7 chapters will be read, exactly as it is written." in said
    assert "of listening." in said


def test_a_chapter_is_left_out_with_the_mouse_and_taken_back_with_the_keyboard(ghost):
    ghost.click(ghost.item("CheckBox", label="Read Chapter II aloud"))
    assert chapters(ghost)[1].excluded
    assert "Every word of 6 chapters" in ghost.words()
    assert "left out" in ghost.words()
    ghost.items("ContentsRow")[0].forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_Down)
    ghost.press(Qt.Key.Key_Space)
    assert not chapters(ghost)[1].excluded


def test_nothing_is_promised_when_every_chapter_is_left_out(ghost):
    left_out = [c.model_copy(update={"excluded": True}) for c in chapters(ghost)]
    assert promise(left_out).startswith("No chapter will be read.")


def test_a_chapter_gets_another_name(ghost):
    ghost.items("ContentsRow")[2].forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_F2)
    ghost.type("The Blood-stain")
    ghost.press(Qt.Key.Key_Return)
    assert chapters(ghost)[2].title == "The Blood-stain"
    assert "The Blood-stain" in ghost.words()
    assert ghost.items("ContentsRow")[2].hasActiveFocus(), "the page is still open"


def test_escape_leaves_the_name_as_it_was(ghost):
    before = chapters(ghost)[2].title
    ghost.items("ContentsRow")[2].forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_F2)
    ghost.type("Nonsense")
    ghost.press(Qt.Key.Key_Escape)
    assert chapters(ghost)[2].title == before
    assert "Nonsense" not in ghost.words()


def test_enter_opens_the_script_of_a_chapter(ghost):
    ghost.items("ContentsRow")[4].forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_Return)
    place = ghost.hub.navigation.place
    assert (place.section, place.part) == ("script", "4")


def test_what_is_left_out_is_shown_word_by_word(ghost):
    assert "MISS VIRGINIA E. OTIS" not in ghost.words()
    group = ghost.item("Disclosure", label="Captions of pictures")
    group.setProperty("open", True)
    ghost.settle()
    said = ghost.words()
    assert "They describe something you cannot see." in said
    assert "MISS VIRGINIA E. OTIS" in said
    assert "line 152" in said


def test_doubts_about_the_chapters_come_with_something_to_do(unread):
    assert "Perhaps a heading was missed." in unread.words()
    unread.click(unread.item("Button", text="Add it again"))
    assert unread.hub.navigation.place.page == "new"


# ---- title, author and cover ----


def test_the_details_of_a_book_are_corrected_together_with_its_cover(ghost, tmp_path):
    picture = QImage(20, 30, QImage.Format.Format_RGB32)
    picture.fill("#ff0000")
    assert picture.save(str(tmp_path / "cover.png"))
    ghost.click(ghost.item("Button", text="Edit title, author and cover"))
    ghost.click(ghost.item("TextField", label="Translator"))
    ghost.type("Nobody")
    details = page(ghost).details
    assert details.isPicture(QUrl.fromLocalFile(str(tmp_path / "cover.png")))
    assert not details.isPicture(QUrl.fromLocalFile(str(tmp_path / "cover.pdf")))
    ghost.click(ghost.item("Button", text="Save details"))
    wait_until(lambda: "Details saved." in ghost.words(), "the notice")
    known = ghost.served.client.project(GHOST).metadata
    assert (known.title, known.translator) == ("The Canterville Ghost", "Nobody")
    details.save({"title": "The Ghost"}, QUrl.fromLocalFile(str(tmp_path / "cover.png")))
    wait_until(lambda: ghost.window.title() == "The Ghost – Recitara", "the new title")
    assert ghost.served.client.project(GHOST).has_cover


def test_a_book_cannot_lose_its_title(ghost):
    ghost.click(ghost.item("Button", text="Edit title, author and cover"))
    ghost.item("TextField", label="Title").enter("")
    ghost.settle()
    assert "A book needs a title." in ghost.words()
    assert ghost.item("Button", text="Save details").property("enabled") is False


# ---- the first reading ----


def test_a_book_is_read_from_the_button_to_the_cast(unread):
    unread.click(unread.item("Button", text="Read the book"))
    wait_until(lambda: unread.items("JobStatus"), "the progress")
    assert "You can close the window." in unread.words()
    # The scripts are there first; then it looks for unusual words.
    wait_until(lambda: "The book has been read" in unread.words(), "the end of the reading")
    assert "It was read by rules, without AI." in unread.words()
    unread.click(unread.item("Button", text="Meet the cast"))
    assert unread.hub.navigation.place.section == "cast"


def test_a_reading_can_be_stopped(open_window):
    sample = open_window("reading", theme="light")
    sample.window.resize(1440, 900)
    sample.show("text", GHOST)
    sample.click(sample.item("Button", text="Stop"))
    wait_until(lambda: not sample.hub.jobs.active, "the end of the work")
    sample.settle()
    assert not sample.items("JobStatus")


def test_a_reading_that_cannot_begin_says_why_next_to_the_button(unread, monkeypatch):
    def refuse(*_, **__):
        raise RecitaraError("This model needs a key.")

    monkeypatch.setattr("recitara.client.Client.analyse", refuse)
    unread.click(unread.item("Button", text="Read the book"))
    wait_until(lambda: "This model needs a key." in unread.words(), "the reason")
    assert "The reading did not start" in unread.words()
    assert unread.item("Button", text="Read the book").property("enabled") is True


def test_questions_are_carried_to_a_chat_and_back(unread, monkeypatch):
    seen_on_screen = Event()
    find = RelayModel._read_answer

    def not_before_we_have_looked(self, stem: str) -> str | None:
        return find(self, stem) if seen_on_screen.is_set() else None

    monkeypatch.setattr(RelayModel, "_read_answer", not_before_we_have_looked)
    reading = page(unread).reading
    reading.models.chooseReader("relay")
    unread.settle()
    unread.click(unread.item("Button", text="Read the book"))
    wait_until(lambda: "Question 1 is ready for you" in unread.words(), "the question")
    unread.click(unread.item("Button", text="Copy the question"))
    assert "Chapter 1" in QGuiApplication.clipboard().text()
    assert "Copied" in unread.words()
    # The keyboard is where the answer goes.
    unread.type('{"names": ["Ogilvy"]}')
    unread.click(unread.item("Button", text="Hand in the answer"))
    wait_until(lambda: "Checking the answer…" in unread.words(), "the note")
    seen_on_screen.set()
    wait_until(lambda: "Question 2 is ready for you" in unread.words(), "the next question")
    assert unread.item("TextArea", label="Paste the answer here").property("text") == ""
    reading.answer('{"names": ["Ogilvy"]}')
    wait_until(lambda: reading.done, "the end of the reading")
    wait_until(lambda: "is ready for you" not in unread.words(), "the desk to be cleared")


def test_an_answer_that_cannot_be_used_is_refused_with_a_reason(unread):
    reading = page(unread).reading
    reading.models.chooseReader("relay")
    reading.start()
    wait_until(lambda: "Question 1 is ready for you" in unread.words(), "the question")
    unread.settle()
    field = unread.item("TextArea", label="Paste the answer here")
    unread.click(field)
    unread.type('{"names": ["Ogi')
    asked = reading.question["text"]
    unread.click(unread.item("Button", text="Hand in the answer"))
    wait_until(lambda: "This answer cannot be used" in unread.words(), "the reason")
    assert "It is not complete" in unread.words()
    assert "Question 1 is ready for you" in unread.words()
    assert field.property("text") == '{"names": ["Ogi', "it can be mended"
    assert reading.question["text"] == asked
    unread.click(unread.item("Button", text="Copy a message to your chat about it"))
    assert "Please answer the original request again" in QGuiApplication.clipboard().text()
    # The same once more changes nothing, and says so.
    unread.click(unread.item("Button", text="Hand in the answer"))
    wait_until(lambda: "the same answer as before" in unread.words(), "the reason")
    assert field.property("text") == '{"names": ["Ogi'
    unread.click(field)
    unread.press(Qt.Key.Key_End, Qt.KeyboardModifier.ControlModifier)
    unread.type('lvy"]}')
    unread.click(unread.item("Button", text="Hand in the answer"))
    wait_until(lambda: "Question 2 is ready for you" in unread.words(), "the next question")
    assert field.property("text") == ""
    assert "This answer cannot be used" not in unread.words()


def test_an_answer_that_did_not_arrive_is_not_lost(unread, monkeypatch):
    reading = page(unread).reading
    reading.models.chooseReader("relay")
    reading.start()
    wait_until(lambda: reading.question, "the question")

    def refuse(*_):
        raise RecitaraError("The service has gone away.")

    monkeypatch.setattr("recitara.client.Client.answer", refuse)
    unread.settle()
    field = unread.item("TextArea", label="Paste the answer here")
    field.setProperty("text", "A long answer")
    unread.settle()
    unread.click(unread.item("Button", text="Hand in the answer"))
    wait_until(lambda: "The answer did not arrive" in unread.words(), "the reason")
    assert field.property("text") == "A long answer"
    assert unread.item("Button", text="Hand in the answer").property("enabled") is True


def test_whoever_read_the_book_is_named():
    known = AnalysisRecord(model="home:small:7b", finished_at=START)
    assert who_read(known) == "small:7b worked out who speaks, and how."
    assert stopped_because(job(state=JobState.FAILED, error="No.")) == "No."
    assert stopped_because(job()) == ""
