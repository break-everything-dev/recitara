"""Making the audiobook: choosing, one button, and watching it happen."""

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from sampled import SampledWindow, wait_until
from window_builders import job

from recitara.contract.jobs import JobKind, Question
from recitara.ports import RecitaraError

GHOST = "the-canterville-ghost"


@pytest.fixture
def make(window: SampledWindow) -> SampledWindow:
    """The Make page of a book of which two chapters are recorded."""
    window.show("make", GHOST)
    return window


def settings(sample: SampledWindow):
    return sample.served.client.project(GHOST).settings


def test_one_button_leads_to_finished_files(make, monkeypatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(
        "PySide6.QtGui.QDesktopServices.openUrl",
        staticmethod(lambda url: opened.append(url.toLocalFile()) or True),
    )
    assert "5 chapters, about 25 min, full cast, dramatic" in make.words()
    make.click(make.item("Button", text="Finish the audiobook"))
    wait_until(lambda: "Step 1 of 2" in make.words(), "the studio")
    wait_until(lambda: "recording now" in make.words(), "the chapter")
    wait_until(lambda: make.recitara.bridge.book.make.studio.line["words"], "the line")
    (job,) = make.hub.jobs.active
    assert job.kind is JobKind.MAKE
    wait_until(lambda: not make.hub.jobs.active, "the end", patience=90)
    wait_until(lambda: "Every chapter is recorded. The files are ready." in make.words(), "it all")
    assert "Wrote" in make.words()
    make.click(make.item("Button", text="Open the folder"))
    assert len(list(Path(opened[0]).glob("*.mp3"))) == 7
    make.click(make.item("Button", text="Listen to it"))
    assert make.hub.navigation.place.section == "listen"


def test_choices_show_at_once_and_are_kept(make) -> None:
    make.click(make.item("Words", text="Single reader"))
    assert "single reader, dramatic" in make.words()
    make.click(make.item("Words", text="Let the scenes be heard"))
    assert not make.items("SoundDiagram")
    assert "without background sounds" in make.words()
    make.click(make.item("CheckBox", text="M4B audiobook"))
    make.click(make.item("CheckBox", text="MP3"))
    assert "written as M4B files" in make.words()
    assert make.item("CheckBox", text="M4B audiobook").property("fixed")
    make.settle()
    kept = settings(make)
    assert (kept.cast_mode, kept.soundscape.enabled) == ("single_reader", False)
    assert kept.output.formats == ("m4b",)


def test_a_slider_is_saved_when_it_is_let_go(make) -> None:
    (scene,) = make.items("Slider", label="During a scene")
    handle = next(i for i in make.items() if i.parentItem() is scene and i.activeFocusOnTab())
    handle.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    make.press(Qt.Key.Key_Right)
    assert scene.property("words") == "6 %"
    assert settings(make).soundscape.bed_level == pytest.approx(0.06)
    assert settings(make).soundscape.cue_level == pytest.approx(0.5)


def test_high_resolution_is_one_step_further_in(make) -> None:
    assert "Resolution" not in make.words()
    make.click(make.item("Words", text="More formats and high resolution"))
    make.recitara.bridge.book.make.choices.setResolution("96000/24")
    make.click(make.item("CheckBox", text="FLAC"))
    assert "24 bit applies to FLAC and WAV." in make.words()
    make.settle()
    kept = settings(make).output
    assert (kept.sample_rate, kept.bit_depth, "flac" in kept.formats) == (96000, 24, True)


def test_the_steps_can_be_taken_one_by_one(make) -> None:
    make.click(make.item("Words", text="One step at a time"))
    assert "2 of 7 chapters recorded" in make.words()
    make.click(make.item("Button", text="Only write the files"))
    wait_until(lambda: make.served.client.output(GHOST), "the files")
    wait_until(lambda: not make.hub.jobs.active, "the end")
    wait_until(lambda: "2 files" in make.words(), "their number")
    assert len(make.served.client.output(GHOST)) == 2


def test_work_can_be_stopped_and_what_is_finished_is_kept(open_window) -> None:
    sample = open_window("recording")
    sample.show("make", GHOST)
    assert "Choices for this recording" in sample.words()
    sample.click(sample.item("Button", text="Stop"))
    wait_until(lambda: not sample.hub.jobs.active, "the end")
    sample.settle()
    assert sample.items("Button", text="Finish the audiobook")


def test_a_book_that_cannot_be_made_says_why_where_the_button_is(make, monkeypatch) -> None:
    def refuse(*_, **__) -> None:
        raise RecitaraError("The program ffmpeg was not found.")

    monkeypatch.setattr("recitara.client.Client.make", refuse)
    make.click(make.item("Button", text="Finish the audiobook"))
    wait_until(lambda: "It did not start" in make.words(), "the reason")
    assert "The program ffmpeg was not found." in make.words()


def test_a_book_nobody_has_read_can_be_made_as_well(window) -> None:
    window.show("make", "the-yellow-wallpaper")
    assert "First the book is read, to find out who speaks and how." in window.words()
    window.click(window.item("Button", text="Make the audiobook"))
    wait_until(lambda: "The files are ready." in window.words(), "the end")
    made = window.hub.jobs.latest(window.hub.navigation.place.book).result
    assert made.analysed.chapters == made.rendered.recorded == (0,)


@pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="needs a sound system on other computers"
)
def test_a_chapter_can_be_heard_from_here(make) -> None:
    make.click(make.item("PlayButton", what="Chapter II"))
    speaker = make.hub.loudspeaker
    assert (speaker.track, speaker.book) == (f"chapter {GHOST} 1", GHOST)
    wait_until(lambda: speaker.state == "playing", "the sound")
    make.click(make.item("PlayButton", what="Chapter II"))
    wait_until(lambda: speaker.state == "paused", "the silence")


def test_another_engine_can_be_chosen_here(make) -> None:
    assert "spoken by Kokoro" in make.words()
    make.recitara.bridge.book.make.engine.choose("piper")
    wait_until(lambda: "spoken by Piper" in make.words(), "the other voices")
    make.settle()
    assert settings(make).engine == "piper"


def test_who_reads_first_is_asked_only_while_it_matters(make, monkeypatch) -> None:
    asked: list[tuple[str, str]] = []
    assert not make.items("ModelPicker")
    make.show("make", "frankenstein")
    page = make.recitara.bridge.book.make
    wait_until(lambda: make.items("ModelPicker"), "the choice")

    def remember(client, book, *, provider="", model="", **_):
        asked.append((provider, model))
        raise RecitaraError("Not now.")

    monkeypatch.setattr("recitara.client.Client.make", remember)
    page.start()
    make.settle()
    page.model.chooseReader("relay")
    page.start()
    make.settle()
    assert asked == [("", ""), ("relay", "")]


def test_a_reading_by_hand_leads_to_its_question(make) -> None:
    question = Question(number=1, text="Who speaks?", answer_file="/answer.txt")
    waiting = job(kind=JobKind.MAKE, subject=GHOST, stage="analyse", question=question)
    make.hub.jobs.remember(waiting)
    make.settle()
    assert "Waiting for your answer" in make.words()
    make.click(make.item("Button", text="Answer the question"))
    assert make.hub.navigation.place.section == "text"


def test_the_sliders_say_what_they_are_about(make) -> None:
    assert "How loud the sound behind a whole scene is, compared with the voice." in make.words()
    assert "How loud a sound gets at the words that mention it" in make.words()
