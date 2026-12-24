"""The script page: reading it, correcting it, and the sounds around it."""

from itertools import pairwise

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from sampled import SampledWindow, wait_until

from recitara.desktop.bridge.script import ScriptBridge
from recitara.domain.script import ChapterScript, Segment
from recitara.ports import RecitaraError

GHOST = "the-canterville-ghost"
UNSURE = "c0-p5-s0"
MRS_UMNEY = "c0-p9-s1"


@pytest.fixture
def ghost(window) -> SampledWindow:
    """The first chapter of the Canterville Ghost, in a window with room for notes."""
    window.window.resize(1440, 900)
    window.show("script", GHOST, "0")
    wait_until(lambda: page(window).set, "the chapter")
    window.settle()
    return window


def page(sample: SampledWindow) -> ScriptBridge:
    return sample.recitara.bridge.book.script


def script(sample: SampledWindow, chapter: int = 0) -> ChapterScript:
    """What the service has, whatever the window shows."""
    wait_until(lambda: not sample.hub.link.busy, "the answers")
    return sample.served.client.script(GHOST, chapter).value


def line(sample: SampledWindow, segment: str) -> Segment:
    return next(s for s in script(sample).segments if s.id == segment)


def around_the_text(sample: SampledWindow) -> QQuickItem:
    """What the page scrolls in."""
    return max(sample.items("Scroll"), key=lambda item: item.property("contentHeight"))


def click_words(sample: SampledWindow, words: str) -> None:
    """Click on words of the book, after scrolling to them."""
    text = page(sample).text
    start = text.page.chapter.text.index(words)
    prose: QQuickItem = sample.item("Prose")
    place = text.placeOf(start)
    page(sample).reveal.emit(place.top(), place.bottom())
    sample.settle()
    piece = next(text.page.stretches(start, start + 1))
    point = prose.mapToScene(QPointF(piece.left + 2, piece.baseline - 4)).toPoint()
    QTest.mouseClick(sample.window, Qt.MouseButton.LeftButton, pos=point)
    sample.settle()


# ---- finding one's way ----


def test_a_book_that_was_not_read_says_what_to_do_first(window):
    window.show("script", "the-war")
    assert "The script is still blank" in window.words()
    window.click(window.item("Button", text="Go to the first reading"))
    assert window.hub.navigation.place.section == "text"


def test_names_and_sounds_stand_beside_the_text(ghost):
    names = [item.property("name") for item in ghost.items("ScriptName")]
    assert names[0] == "Lord Canterville"
    page(ghost).reveal.emit(2700, 2800)
    ghost.settle()
    said = ghost.words()
    assert "The library of Canterville Chase" in said
    assert "Rooks passing overhead, wings only" in said
    assert "The rooks pass silently, so only wings are heard." in said


def test_notes_never_cover_each_other(ghost):
    for top in range(0, 9000, 700):
        page(ghost).reveal.emit(top, top + 10)
        ghost.settle(0.02)
        for kind in ("ScriptName", "ScriptMarginNote"):
            notes = sorted(ghost.items(kind), key=lambda item: item.y())
            for above, below in pairwise(notes):
                assert above.y() + above.height() <= below.y() + 0.5


def test_chapters_are_turned_with_the_arrows_and_the_list(ghost):
    ghost.click(ghost.item("IconButton", label="Next chapter"))
    assert ghost.hub.navigation.place.part == "1"
    wait_until(lambda: page(ghost).set, "the next chapter")
    assert ghost.item("IconButton", label="Previous chapter").property("enabled") is True
    page(ghost).contents.openChapter("6")
    ghost.settle()
    assert ghost.item("IconButton", label="Next chapter").property("enabled") is False


def test_a_page_is_where_one_left_it(ghost):
    scroll = around_the_text(ghost)
    scroll.setProperty("contentY", 1500.0)
    ghost.settle()
    ghost.press(Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier)
    ghost.press(Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    ghost.settle()
    scroll = around_the_text(ghost)
    assert scroll.property("contentY") == 1500


def test_a_quotation_leads_to_its_line(ghost):
    start = page(ghost).text.page.chapter.text.index("I bid you welcome")
    ghost.hub.navigation.openTextAt(0, start)
    ghost.settle()
    assert page(ghost).current == MRS_UMNEY
    assert page(ghost).note.kind == "line"
    top = page(ghost).text.box(MRS_UMNEY).top()
    y = ghost.item("Prose").mapToScene(QPointF(0, top)).y()
    assert 64 < y < 900


def test_a_link_is_followed_once_and_not_after_every_change(ghost):
    ghost.hub.navigation.openPart("script", "0", MRS_UMNEY)
    ghost.settle()
    page(ghost).choose(UNSURE)
    page(ghost).confirm()
    page(ghost).choose(UNSURE)
    assert line(ghost, UNSURE).speaker_basis == "user"
    ghost.settle(0.4)  # The news of the change comes round.
    assert page(ghost).current == UNSURE
    ghost.hub.navigation.openSection("text")
    ghost.settle()
    ghost.hub.navigation.back()
    ghost.settle()
    assert page(ghost).current == MRS_UMNEY, "going back leads to the line again"


def test_one_book_after_the_other_leaves_nothing_behind(window):
    window.show("script", "middlemarch")
    window.show("script", GHOST, "0", MRS_UMNEY)
    assert page(window).current == MRS_UMNEY  # The fixture looks for complaints of Qt.


# ---- a line ----


def test_a_click_on_a_line_opens_its_note(ghost):
    click_words(ghost, "I bid you welcome")
    note = ghost.item("ScriptLineNote")
    assert note.isVisible()
    assert ghost.item("Select", label="Who speaks").property("value") == "mrs-umney"
    assert "said in a quaint, old-fashioned manner" in ghost.words()
    ghost.press(Qt.Key.Key_Escape)
    assert not ghost.items("ScriptLineNote")
    assert page(ghost).current == MRS_UMNEY


def test_an_unsure_line_is_settled_with_one_press(ghost):
    ghost.click(ghost.item("IconButton", label="Next line to check"))
    assert page(ghost).current == UNSURE
    assert "The reading was not sure who says this." in ghost.words()
    ghost.click(ghost.item("Button", text="Yes, Mr. Hiram B. Otis"))
    assert line(ghost, UNSURE).speaker_basis == "user"
    wait_until(lambda: "Nothing to check in this chapter" in ghost.words(), "the good news")
    onwards = page(ghost).contents.checkNext
    ghost.click(ghost.item("Button", text=onwards["text"]))
    assert ghost.hub.navigation.place.part == onwards["chapter"]


def test_a_line_gets_another_voice_and_another_mood(ghost):
    page(ghost).choose(MRS_UMNEY)
    ghost.settle()
    ghost.item("Select", label="Who speaks").picked.emit("washington-otis")
    ghost.item("Select", label="Mood").picked.emit("afraid")
    changed = line(ghost, MRS_UMNEY)
    assert (changed.speaker, changed.delivery.emotion) == ("washington-otis", "afraid")
    assert changed.delivery.loudness == "soft"
    assert "Your choice" in ghost.words()
    names = {i.property("line"): i.property("name") for i in ghost.items("ScriptName")}
    assert names[MRS_UMNEY] == "Washington Otis"


def test_nuances_are_there_for_who_wants_them(ghost):
    page(ghost).choose(MRS_UMNEY)
    ghost.settle()
    ghost.item("ScriptLineNuances").setProperty("open", True)
    ghost.settle()
    ghost.click(ghost.item("CheckBox", text="trembling"))
    ghost.item("Slider", label="Pace").settled.emit(1.2)
    assert line(ghost, MRS_UMNEY).delivery.vocalisations == ("trembling",)
    assert line(ghost, MRS_UMNEY).delivery.pace == 1.2
    assert "quicker" in ghost.words()


def test_a_line_can_be_heard_before_the_book_is_recorded(ghost, monkeypatch):
    asked = []
    player = ghost.hub.loudspeaker._player
    monkeypatch.setattr(player, "play", lambda file, _: asked.append(file.read_bytes()[:4]))
    page(ghost).choose(MRS_UMNEY)
    ghost.settle()
    ghost.click(ghost.item("PlayButton", text="Hear it"))
    wait_until(lambda: asked, "the sound")
    assert asked == [b"RIFF"]
    assert ghost.item("PlayButton", text="Hear it").property("sound") == "loading"


# ---- the keyboard ----


def test_a_whole_chapter_is_corrected_without_the_mouse(ghost):
    ghost.item("Prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_N)
    assert page(ghost).current == UNSURE
    assert not page(ghost).note.kind
    ghost.press(Qt.Key.Key_Return)
    assert ghost.window.activeFocusItem().property("displayText") == "Mr. Hiram B. Otis"
    ghost.press(Qt.Key.Key_Escape)
    assert not page(ghost).note.kind
    ghost.press(Qt.Key.Key_Down)
    segments = [s.id for s in script(ghost).segments]
    assert page(ghost).current == segments[segments.index(UNSURE) + 1]
    ghost.press(Qt.Key.Key_Up)
    ghost.press(Qt.Key.Key_Y)
    assert line(ghost, UNSURE).speaker_basis == "user"


def test_a_click_leads_to_the_line_and_a_key_says_yes(ghost):
    ghost.click(ghost.item("IconButton", label="Next line to check"))
    assert page(ghost).current == UNSURE
    ghost.press(Qt.Key.Key_Y)
    assert line(ghost, UNSURE).speaker_basis == "user"


def test_s_adds_a_sound_to_the_line(ghost):
    page(ghost).visit(MRS_UMNEY)
    ghost.item("Prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_S)
    assert page(ghost).note.kind == "new"
    assert "At which words?" in ghost.words()


def test_a_right_click_offers_what_fits_the_line(ghost):
    page(ghost).visit(UNSURE)
    ghost.settle()
    prose, box = ghost.item("Prose"), page(ghost).text.box(UNSURE)
    piece = next(page(ghost).text.page.stretches(line(ghost, UNSURE).start, 10**6))
    point = prose.mapToScene(QPointF(piece.left + 9, piece.baseline - 4)).toPoint()
    QTest.mouseClick(ghost.window, Qt.MouseButton.RightButton, pos=point)
    ghost.settle()
    assert box.height() > 30
    offered = {item.property("text") for item in ghost.items("MenuItem")}
    assert {
        "Hear the line",
        "Change the line…",
        "Yes, Mr. Hiram B. Otis",
        "Somebody new says this…",
        "Copy the line",
    } <= offered
    ghost.click(ghost.item("MenuItem", text="Copy the line"))
    assert QGuiApplication.clipboard().text().startswith('"Well, so does the family doctor')


def test_the_menu_key_opens_the_same_menu(ghost):
    page(ghost).visit(MRS_UMNEY)
    ghost.item("Prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ghost.press(Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert "Open the voice of Mrs. Umney" in ghost.words()


# ---- sounds ----


def test_a_sound_is_added_at_marked_words(ghost):
    text = page(ghost).text.page.chapter.text
    start = text.index("low curtsey")
    prose, laid = ghost.item("Prose"), page(ghost).text.page
    place = page(ghost).text.placeOf(start)
    page(ghost).reveal.emit(place.top(), place.bottom())
    ghost.settle()

    def at(offset: int):
        piece = next(laid.stretches(offset, offset + 1))
        return prose.mapToScene(QPointF(piece.left + 1, piece.baseline - 4)).toPoint()

    left = Qt.MouseButton.LeftButton
    QTest.mousePress(ghost.window, left, pos=at(start + 1))
    QTest.mouseMove(ghost.window, at(start + 5))
    QTest.mouseMove(ghost.window, at(start + 9))
    QTest.mouseRelease(ghost.window, left, pos=at(start + 9))
    ghost.settle()
    ghost.click(ghost.item("Button", text="Add a sound here"))
    assert "“low curtsey”" in ghost.words(), "whole words, although parts were marked"
    ghost.type("silk rustling")  # without a click: over the text, letters are shortcuts
    ghost.click(ghost.item("Button", text="Add this sound"))
    wait_until(lambda: not page(ghost).note.kind, "the note to close")
    added = next(cue for cue in script(ghost).cues if cue.sound == "silk rustling")
    assert text[added.at : added.until] == "low curtsey"
    assert "Silk rustling" in ghost.words()


def test_a_sound_goes_away_and_comes_back(ghost):
    cue = script(ghost).cues[1]
    page(ghost).openNote("cue", cue.id)
    ghost.settle()
    assert "“a great flight of rooks”" in ghost.words()
    ghost.click(ghost.item("Button", text="Remove this sound"))
    assert cue.id not in [c.id for c in script(ghost).cues]
    ghost.click(ghost.item("Link", text="Put it back"))
    assert cue.sound in [c.sound for c in script(ghost).cues]


def test_a_sound_is_made_softer_and_then_as_loud_as_everywhere(ghost):
    cue = script(ghost).cues[1]
    page(ghost).openNote("cue", cue.id)
    ghost.settle()
    assert "as in the whole book" in ghost.words()
    ghost.click(ghost.item("Button", text="Silence it"))
    assert script(ghost).cues[1].level == 0
    ghost.click(ghost.item("Button", text="As loud as in the whole book"))
    assert script(ghost).cues[1].level is None


def test_a_scene_gets_another_place_and_another_background(ghost):
    scene = script(ghost).scenes[2]
    page(ghost).openNote("scene", scene.id)
    ghost.settle()
    setting = ghost.item("TextField", label="Where it takes place")
    assert setting.property("text") == "The library of Canterville Chase"
    page(ghost).sounds.setSetting("The hall")
    ghost.item("Select", label="The voices sound as if in").picked.emit("hall")
    ghost.click(ghost.item("Button", text="Add a background sound"))
    ghost.click(ghost.item("TextField", label="Another background sound"))
    ghost.type("clock ticking")
    ghost.click(ghost.item("Button", text="Add this sound"))
    changed = script(ghost).scenes[2]
    assert (changed.setting, changed.room) == ("The hall", "hall")
    assert [bed.sound for bed in changed.ambience] == [scene.ambience[0].sound, "clock ticking"]
    assert "Background sound 2" in ghost.words()


def test_one_hears_a_sound_and_learns_where_it_comes_from(ghost, monkeypatch):
    monkeypatch.setattr(ghost.hub.loudspeaker._player, "play", lambda *_: None)
    page(ghost).openNote("cue", script(ghost).cues[0].id)
    ghost.settle()
    ghost.click(ghost.items("PlayButton", text="Hear it")[0])
    wait_until(lambda: page(ghost).sounds.found, "the source")
    assert next(iter(page(ghost).sounds.found.values())) in ghost.words()


# ---- when something does not work ----


def test_a_refused_change_is_taken_back_and_explained(ghost, monkeypatch):
    def refuse(*_, **__):
        raise RecitaraError("This character does not exist.")

    monkeypatch.setattr("recitara.client.Client.update_segment", refuse)
    page(ghost).choose(MRS_UMNEY)
    ghost.settle()
    page(ghost).note.setSpeaker("washington-otis")
    wait_until(lambda: "This character does not exist." in ghost.words(), "the reason")
    assert ghost.item("Select", label="Who speaks").property("value") == "mrs-umney"


def test_a_chapter_that_cannot_be_fetched_says_so_and_can_be_tried_again(ghost, monkeypatch):
    with monkeypatch.context() as broken:

        def refuse(*_):
            raise RecitaraError("The disk is full.")

        broken.setattr("recitara.client.Client.chapter", refuse)
        page(ghost).contents.openChapter("3")
        wait_until(lambda: "The disk is full." in ghost.words(), "the reason")
    ghost.click(ghost.item("Button", text="Try again"))
    wait_until(lambda: page(ghost).set, "the chapter")
    assert "The disk is full." not in ghost.words()


# ---- words, and small windows ----


def test_an_unusual_word_is_heard_changed_and_forgotten_again(ghost):
    ghost.click(ghost.item("Button", text="Pronunciation"))
    wait_until(lambda: ghost.items("UnusualWord"), "the list")
    first = ghost.items("UnusualWord")[0]
    word, before = first.property("word"), first.property("said")
    assert first.property("doubtful") is True
    ghost.click(ghost.items("PlayButton", inside=first)[0])
    wait_until(lambda: ghost.hub.loudspeaker.track == f"word {word} True ", "the sound")

    page(ghost).words.toggle(word)
    ghost.settle()
    ghost.click(ghost.item("TextField", label="Sounds like"))
    ghost.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ghost.type("OH-tis\r")
    wait_until(lambda: ghost.served.client.pronunciations(GHOST) == {word: "OH-tis"}, "the change")
    ghost.settle()
    assert "Your choice" in ghost.words()
    ghost.click(ghost.item("Button", text="Forget my choice"))
    wait_until(lambda: not ghost.served.client.pronunciations(GHOST), "it to be forgotten")
    ghost.settle()
    assert ghost.items("UnusualWord")[0].property("said") == before


def test_a_word_that_is_not_on_the_list_can_be_put_there(ghost):
    ghost.click(ghost.item("Button", text="Pronunciation"))
    wait_until(lambda: ghost.items("UnusualWord"), "the list")
    ghost.type("housekeeper")
    assert not ghost.items("UnusualWord")
    ghost.click(ghost.item("TextField", label="Sounds like"))
    ghost.type("HOUSS-kee-per\r")
    wait_until(
        lambda: ghost.served.client.pronunciations(GHOST) == {"housekeeper": "HOUSS-kee-per"},
        "the new entry",
    )
    wait_until(lambda: ghost.items("UnusualWord", word="housekeeper"), "it to be on the list")


def test_a_small_window_has_signs_in_the_margin_and_the_note_below(ghost):
    ghost.window.resize(960, 640)
    ghost.settle()
    assert not ghost.items("ScriptMarginNote")
    page(ghost).reveal.emit(2700, 2800)
    ghost.settle()
    ghost.click(ghost.items("IconButton", symbol="audio-waveform")[0])
    note = ghost.item("ScriptCueNote")
    assert note.property("docked") is True
    top = note.mapToScene(QPointF(0, 0)).y()
    cue_top = page(ghost).note.top
    line_y = ghost.item("Prose").mapToScene(QPointF(0, cue_top)).y()
    assert 64 <= line_y < top, "the words stay in view above their note"


def note_of(sample: SampledWindow, subject: str) -> QQuickItem:
    """A scene or a sound in the margin, after scrolling to it."""
    top = next(n["at"] for n in page(sample).margins._notes if n["subject"] == subject)
    around_the_text(sample).setProperty("contentY", float(top))
    sample.settle()
    return sample.item("ScriptMarginNote", subject=subject)


def test_every_note_begins_with_its_own_words(ghost):
    first, second = script(ghost).scenes[:2]
    ghost.click(note_of(ghost, first.id))
    ghost.click(ghost.item("TextField", label="Where it takes place"))
    ghost.type("X")
    ghost.click(ghost.item("Button", text="Add a background sound"))
    ghost.click(ghost.item("TextField", label="Another background sound"))
    ghost.type("half a thou")
    ghost.click(note_of(ghost, second.id))
    said = ghost.item("TextField", label="Where it takes place").property("text")
    assert said == second.setting
    assert "half a thou" not in ghost.words()
    assert "X" in script(ghost).scenes[0].setting, "leaving a field keeps what was typed"


def test_the_note_to_the_speaker_belongs_to_its_line(ghost):
    click_words(ghost, "I bid you welcome")
    ghost.item("ScriptLineNuances").setProperty("open", True)
    ghost.settle()
    ghost.click(ghost.item("TextField", label="Note to the speaker"))
    ghost.type("frail")
    click_words(ghost, "I am afraid something")
    assert ghost.item("TextField", label="Note to the speaker").property("text") == ""
    assert line(ghost, MRS_UMNEY).delivery.note == "frail"
