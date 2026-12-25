"""Hearing a recording: the player, the text beside it, doubtful lines, and the files."""

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtTest import QTest
from sampled import SampledWindow, wait_until

from recitara.contract.requests import ProjectPatch
from recitara.domain.settings import OutputSettings, ProductionSettings
from recitara.ports import RecitaraError

GHOST = "the-canterville-ghost"
HOLMES = "the-adventures"
needs_sound = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="needs a sound system on other computers"
)


@pytest.fixture
def listen(window: SampledWindow) -> SampledWindow:
    """The player with the first chapter of a book of which two are recorded."""
    window.show("listen", GHOST)
    page = window.recitara.bridge.book.listen
    wait_until(lambda: page.following.ready and page.following.playable, "the text")
    wait_until(lambda: page.checks.ready, "the check")
    window.settle()
    return window


def page_of(sample: SampledWindow):
    return sample.recitara.bridge.book.listen


def speaker_of(sample: SampledWindow):
    return sample.hub.loudspeaker


def click_words(sample: SampledWindow, words: str) -> int:
    """Click on words of the chapter, and return their place in the text."""
    page = page_of(sample)
    offset = page.book.chapter(page.chapter).value.text.index(words)
    printed = page.following.text
    row = printed.placeOf(offset)  # The whole line of print; the words are somewhere in it.
    y = row.center().y()
    x = next(x for x in range(int(row.width())) if printed.offsetAt(x, y) >= offset)
    prose = sample.item("Prose")
    spot = prose.mapToScene(QPointF(x + 3, y)).toPoint()
    assert 0 < spot.y() < sample.window.height() - 84, "the words are not in view"
    QTest.mouseClick(sample.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
    sample.settle()
    return offset


def heard(sample: SampledWindow) -> str:
    """The words that are lit up."""
    page = page_of(sample)
    words = page.following._heard
    return page.book.chapter(page.chapter).value.text[slice(*words)].strip() if words else ""


def test_the_page_shows_what_can_be_heard_and_what_needs_an_ear(listen) -> None:
    said = listen.words()
    for words in (
        "17 min recorded",
        "10 min, 2 lines to hear",
        "We listened to all 52 lines. 2 lines need your ear.",
        "“Eleanore” sounded like “Eleanor”.",
        "0:00 of 9:50",
        "5 chapters are not recorded yet and will be missing.",
    ):
        assert words in said


@needs_sound
def test_a_click_on_a_sentence_plays_it_and_the_light_follows(listen) -> None:
    speaker = speaker_of(listen)
    click_words(listen, "Indeed, Lord Canterville")
    wait_until(lambda: speaker.state == "playing", "the sound")
    wait_until(lambda: heard(listen).startswith("Indeed, Lord Canterville"), "the light")
    click_words(listen, "since my grandaunt")
    wait_until(lambda: heard(listen).startswith('"since my grandaunt'), "the next light")
    assert 33 < speaker.position < 40


@needs_sound
def test_the_player_is_steered_with_the_keyboard(listen) -> None:
    speaker = speaker_of(listen)
    listen.item("PlayButton", size="large").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    listen.press(Qt.Key.Key_Space)
    wait_until(lambda: speaker.state == "playing", "the sound")
    page_of(listen).seek(100)
    listen.press(Qt.Key.Key_Right)
    assert speaker.position > 109
    listen.press(Qt.Key.Key_Left)
    listen.press(Qt.Key.Key_Left)
    assert speaker.position < 95
    listen.press(Qt.Key.Key_Plus)
    assert speaker.rate == pytest.approx(1.1)
    listen.press(Qt.Key.Key_M)
    assert speaker.muted
    listen.press(Qt.Key.Key_Space)
    wait_until(lambda: speaker.state == "paused", "the silence")
    listen.press(Qt.Key.Key_N)
    assert page_of(listen).chapter == 1
    assert listen.hub.navigation.place.part == "1"


@needs_sound
def test_the_page_turns_with_the_player_and_begins_there_next_time(listen, open_window) -> None:
    speaker, page = speaker_of(listen), page_of(listen)
    page.play_from(585.0)
    wait_until(lambda: speaker.state == "playing", "the sound")
    speaker.seek(speaker.duration)
    wait_until(lambda: page.chapter == 1 and speaker.state == "playing", "the next chapter")
    page.seek(42.0)
    listen.click(listen.item("PlayButton", size="large"))
    wait_until(lambda: speaker.state == "paused", "the silence")

    listen.show("library")
    listen.close()
    again = open_window()
    again.show("listen", GHOST)
    page = page_of(again)
    assert page.chapter == 1
    assert page.position == pytest.approx(42, abs=2)
    page.playOrPause()
    wait_until(lambda: speaker_of(again).state == "playing", "the sound")
    assert speaker_of(again).position == pytest.approx(42, abs=3)


@needs_sound
def test_another_sound_does_not_lose_the_place(listen) -> None:
    from recitara.desktop.bridge.loudspeaker import Track

    page_of(listen).play_from(200.0)
    wait_until(lambda: speaker_of(listen).state == "playing", "the sound")
    line = Track("line", lambda client: client.preview(GHOST, 0, "c0-p1-s0"))
    speaker_of(listen).toggle(line)
    assert page_of(listen).state == "idle"
    assert page_of(listen).position == pytest.approx(200, abs=2)


@needs_sound
def test_a_doubtful_line_is_heard_from_just_before_it(listen) -> None:
    listen.click(listen.items("Button", text="Hear it")[0])
    wait_until(lambda: speaker_of(listen).state == "playing", "the line")
    assert "7:12 of 9:50" in listen.words() or "7:13 of 9:50" in listen.words()


def test_a_line_that_sounds_fine_is_not_mentioned_again_unless_undone(listen) -> None:
    listen.click(listen.items("Button", text="Sounds fine")[0])
    assert "1 line needs your ear." in listen.words()
    assert "The line of Mrs. Umney sounds fine." in listen.words()
    assert len(listen.items("Finding")) == 1
    listen.settle()
    assert listen.served.client.chapters(GHOST)[0].checks.accepted == 1
    listen.click(listen.item("Link", text="Undo"))
    assert len(listen.items("Finding")) == 2


def test_a_line_is_recorded_again_while_one_goes_on_listening(listen) -> None:
    before = listen.served.client.script(GHOST, 0).value
    listen.click(listen.items("Button", text="Record it again")[0])
    wait_until(lambda: "Recording this line again." in listen.words(), "the notice")
    wait_until(lambda: listen.hub.jobs.active, "the work")
    after = listen.served.client.script(GHOST, 0).value
    changed = [a.id for a, b in zip(after.segments, before.segments, strict=True) if a != b]
    assert len(changed) == 1
    wait_until(lambda: not listen.hub.jobs.active, "the end")


def test_a_whole_chapter_is_recorded_again_after_a_question(listen) -> None:
    listen.click(listen.item("Button", text="Record this chapter again"))
    assert "Every line is spoken afresh" in listen.words()
    listen.click(listen.item("Button", text="Record it again", look="solid"))
    wait_until(lambda: listen.hub.jobs.active, "the work")
    assert not any(b.isEnabled() for b in listen.items("Button", text="Record it again"))


def test_changing_how_a_line_is_said_leads_to_the_script(listen) -> None:
    listen.click(listen.items("Link", text="Change how it is said")[0])
    place = listen.hub.navigation.place
    assert (place.section, place.part) == ("script", "0")
    assert place.detail.startswith("c0-p")


@needs_sound
def test_a_newer_recording_is_offered_and_not_forced_upon_the_listener(listen) -> None:
    page, speaker = page_of(listen), speaker_of(listen)
    listen.hub.navigation.openPart("listen", "1")
    page.play_from(3.0)
    wait_until(lambda: speaker.state == "playing", "the sound")
    page.checks.recordChapter()
    wait_until(lambda: listen.hub.jobs.active, "the work")
    wait_until(lambda: not listen.hub.jobs.active, "the end")
    wait_until(lambda: page.outdated, "the newer recording")
    assert speaker.state == "playing"
    assert "This chapter has been recorded again since." in listen.words()
    listen.click(listen.item("Button", text="Hear the new recording"))
    wait_until(lambda: speaker.state == "playing" and not page.outdated, "the new one")


def test_files_are_written_here_and_copied_to_a_folder(listen, tmp_path: Path) -> None:
    listen.click(listen.item("Button", text="Write MP3 files"))
    wait_until(lambda: "A part of your audiobook is ready" in listen.words(), "the files")
    wait_until(lambda: "Write the files again" in listen.words(), "the end")
    page_of(listen).takeAway.copyTo(QUrl.fromLocalFile(str(tmp_path / "stick")))
    wait_until(lambda: "2 files copied to" in listen.words(), "the copies")
    assert len(list((tmp_path / "stick" / "The Canterville Ghost").glob("*.mp3"))) == 2


def test_files_say_when_they_are_out_of_date_and_where_they_are(window) -> None:
    window.show("listen", HOLMES)
    wait_until(lambda: "7 files" in window.words(), "the files")
    window.click(window.item("Words", text="Single files, and where they are"))
    lines = window.items("OutputFileLine")
    assert len(lines) == 7
    assert lines[0].property("address").startswith("file://")
    window.click(lines[0])
    assert window.items("MenuItem", text="Show it in its folder")
    window.press(Qt.Key.Key_Escape)
    other = ProductionSettings(output=OutputSettings(bitrate_kbps=320))
    window.served.client.update_project(
        window.hub.navigation.place.book, ProjectPatch(settings=other)
    )
    wait_until(lambda: "Something changed since the last export." in window.words(), "the hint")


def test_files_that_cannot_be_written_say_why_in_their_place(listen, monkeypatch) -> None:
    def refuse(*_, **__) -> None:
        raise RecitaraError("The disk is full.")

    monkeypatch.setattr("recitara.client.Client.export", refuse)
    listen.click(listen.item("Button", text="Write MP3 files"))
    wait_until(lambda: "The files were not written" in listen.words(), "the reason")
    assert "The disk is full." in listen.words()


def test_a_book_without_a_recording_says_where_to_get_one(window) -> None:
    window.show("listen", "frankenstein")
    assert "Nothing to hear yet" in window.words()
    window.click(window.item("Button", text="Go to the recording"))
    assert window.hub.navigation.place.section == "make"


def test_the_right_mouse_button_offers_what_can_be_done_with_a_line(listen) -> None:
    prose = listen.item("Prose")
    place = page_of(listen).following.text.placeOf(200)
    spot = prose.mapToScene(QPointF(place.x() + 3, place.center().y())).toPoint()
    QTest.mouseClick(
        listen.window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, spot
    )
    listen.settle()
    assert listen.items("MenuItem", text="Play from here")
    listen.click(listen.item("MenuItem", text="Change how it is said"))
    place = listen.hub.navigation.place
    assert (place.section, place.part, place.detail) == ("script", "0", "c0-p1-s0")


@needs_sound
def test_a_chapter_can_be_played_from_its_menu(listen) -> None:
    listen.window.resize(1440, 900)
    listen.settle()
    second = listen.items("ListRow")[1]
    listen.click(second, Qt.MouseButton.RightButton)
    listen.click(listen.item("MenuItem", text="Play it"))
    wait_until(lambda: speaker_of(listen).title == "Chapter II", "the chapter")
    assert page_of(listen).chapter == 1


@needs_sound
def test_what_plays_stays_within_reach_on_every_page(listen) -> None:
    page_of(listen).play_from(100.0)
    wait_until(lambda: speaker_of(listen).state == "playing", "the sound")
    listen.show("cast", "middlemarch")
    assert listen.items("Link", text="Chapter I, The Canterville Ghost")
    listen.show("library")
    listen.click(listen.item("IconButton", label="Pause"))
    wait_until(lambda: speaker_of(listen).state == "paused", "the silence")
    listen.click(listen.item("Link", text="Chapter I, The Canterville Ghost"))
    place = listen.hub.navigation.place
    assert (place.book, place.section) == (GHOST, "listen")
    assert page_of(listen).position == pytest.approx(100, abs=5)
