"""The cast page, against the real service, in the hands of a person."""

from operator import itemgetter

import pytest
from PySide6.QtCore import QCoreApplication, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QWheelEvent
from sampled import SampledWindow, wait_until
from test_window_pages import SMALL, nameless, sticking_out
from window_builders import crowd

from recitara.desktop.bridge.navigation import Place, offset_of
from recitara.domain.cast import Cast, Character
from recitara.domain.voice import Gender, Timbre

GHOST = "the-canterville-ghost"
NOVEL = "middlemarch"


@pytest.fixture
def cast(window) -> SampledWindow:
    """The cast of a book, with room for the list and the panel."""
    window.window.resize(1440, 900)
    window.show("cast", GHOST)
    return window


def stored(window: SampledWindow, character: str = "") -> Character:
    """Somebody as the service knows them."""
    known: Cast = window.served.client.cast(GHOST).value
    return known.get(character or person(window).id)


def person(window: SampledWindow):
    return window.recitara.bridge.book.cast.person


def entry(window: SampledWindow, character: str):
    return window.item("CastEntry", character=character)


def open_one(window: SampledWindow, character: str) -> None:
    window.click(window.item("VoiceName", inside=entry(window, character)))
    assert person(window).id == character


def attribute(window: SampledWindow, name: str):
    return window.item("AttributeRow", attribute=name)


def after_answers(window: SampledWindow) -> None:
    wait_until(lambda: not window.hub.link.busy, "the answers")
    window.settle()


def test_the_list_says_what_the_book_says_and_the_first_one_is_open(cast) -> None:
    said = cast.words()
    assert "Leading parts" in said
    assert "Voices together" in said
    assert "A girl’s voice" in said
    assert cast.item("CharacterPanel").property("visible")
    assert person(cast).name == "Narrator"


def test_a_click_opens_somebody_and_a_click_on_a_phrase_says_why(cast) -> None:
    open_one(cast, "virginia-otis")
    assert "Leading part, 27 lines. Also Miss Virginia E. Otis" in cast.words()
    phrases = cast.items("Marked", inside=entry(cast, "sir-simon"))
    hollow = next(p for p in phrases if p.property("text") == "hollow and creaky")
    cast.click(hollow)
    assert person(cast).id == "sir-simon"
    assert attribute(cast, "timbre").property("open")
    assert "“uttering hollow groans”" in cast.words()


def test_a_quotation_leads_to_its_place_in_the_script(cast) -> None:
    cast.show("cast", GHOST, "sir-simon", "timbre")
    cast.click(cast.item("Link", inside=attribute(cast, "timbre")))
    place = cast.hub.navigation.place
    evidence = stored_evidence(cast)
    assert (place.section, place.part) == ("script", str(evidence.span.chapter))
    assert offset_of(place.detail) == evidence.span.start


def stored_evidence(window: SampledWindow):
    return stored(window, "sir-simon").design.timbre.evidence[0]


def test_the_keyboard_goes_from_one_to_the_next_and_into_the_panel_and_back(cast) -> None:
    cast.item("CastList").take()
    cast.press(Qt.Key.Key_Down)
    assert person(cast).id == "virginia-otis"
    cast.press(Qt.Key.Key_Down)
    assert person(cast).id == "sir-simon"
    cast.press(Qt.Key.Key_Return)
    focused = cast.window.activeFocusItem()
    assert focused == cast.item("PlayButton", inside=cast.item("CharacterPanel"), size="large")
    cast.press(Qt.Key.Key_Escape)
    cast.press(Qt.Key.Key_Up)
    assert person(cast).id == "virginia-otis"


def test_tab_stops_once_in_the_list_and_not_at_everybody(cast) -> None:
    cast.item("CastList").take()
    cast.press(Qt.Key.Key_Tab)
    panel, focused = cast.item("CharacterPanel"), cast.window.activeFocusItem()
    assert focused in cast.items(inside=panel)


def test_a_small_window_shows_the_list_until_somebody_is_opened(window) -> None:
    window.window.resize(960, 640)
    window.show("cast", GHOST)
    assert not window.items("CharacterPanel")
    window.item("CastList").take()
    window.press(Qt.Key.Key_Down)
    assert not window.items("CharacterPanel")
    window.press(Qt.Key.Key_Return)
    assert person(window).id == "virginia-otis"
    assert window.item("CharacterPanel")
    assert window.item("CastList").property("slim")
    assert entry(window, "virginia-otis").height() < 120
    window.press(Qt.Key.Key_Escape)
    assert not window.items("CharacterPanel")


def test_the_right_mouse_button_and_the_menu_key_open_the_same_menu(cast) -> None:
    cast.click(cast.item("VoiceName", inside=entry(cast, "sir-simon")), Qt.MouseButton.RightButton)
    cast.click(cast.item("MenuItem", text="Lock this voice"))
    after_answers(cast)
    assert stored(cast, "sir-simon").voice_locked
    cast.item("CastList").take()
    cast.press(Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert cast.item("MenuItem", text="Unlock this voice")
    assert cast.item("MenuItem", text="Show everything about Sir Simon de Canterville")


def test_the_search_finds_other_names_and_says_when_nobody_fits(cast) -> None:
    cast.press(Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    cast.type("minister")
    assert [e.property("name") for e in cast.items("CastEntry")] == ["Mr. Hiram B. Otis"]
    cast.type("x")
    assert "Nobody matches. 12 voices are in this book altogether." in cast.words()
    cast.press(Qt.Key.Key_Escape)
    assert "Nobody matches" not in cast.words()
    assert len(people(cast)) == 12
    assert "Sir Simon de Canterville" in cast.words()


def test_an_attribute_is_changed_at_once_and_a_new_voice_can_be_heard(cast, monkeypatch) -> None:
    heard = listen_in(cast, monkeypatch)
    cast.show("cast", GHOST, "mrs-umney", "gender")
    cast.click(cast.option("Man or boy"))
    assert "A man’s voice" in cast.words()
    after_answers(cast)
    changed = stored(cast)
    assert (changed.design.gender.value, changed.design.gender.basis) == (Gender.MALE, "user")
    assert not changed.voice_locked
    assert "A new voice was chosen to fit the description." in cast.words()
    cast.click(cast.item("PlayButton", text="Hear it"))
    assert heard == ["audition mrs-umney None plain "]


def test_two_changes_in_a_row_do_not_lock_the_voice(cast) -> None:
    """The second must not take back the voice that the first has led to."""
    cast.show("cast", GHOST, "mrs-umney")
    voice = person(cast).voice
    voice.setAttribute("pace", 1.2)
    voice.setAttribute("energy", 0.9)
    voice.setAttribute("age", 30)
    after_answers(cast)
    changed = stored(cast)
    assert (changed.design.pace.value, changed.design.energy.value) == (1.2, 0.9)
    assert not changed.voice_locked


def test_a_slider_reports_the_last_step_of_the_arrow_keys(cast, monkeypatch) -> None:
    sent = []
    client = type(cast.served.client)
    original = client.replace_character
    monkeypatch.setattr(
        client, "replace_character", lambda *a, **k: sent.append(1) or original(*a, **k)
    )
    cast.show("cast", GHOST, "sir-simon", "age")
    slider = cast.item("QQuickSlider", inside=attribute(cast, "age"))
    slider.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    before = slider.property("value")
    for _ in range(3):
        cast.press(Qt.Key.Key_Right)
    assert slider.property("value") == before + 3
    assert f"{round(before) + 3} years" in cast.words()
    wait_until(lambda: sent, "the change")
    after_answers(cast)
    assert len(sent) == 1
    assert stored(cast).phases[0].design.age.value == before + 3


def test_no_more_than_three_words_describe_a_timbre(cast) -> None:
    cast.show("cast", GHOST, "sir-simon", "timbre")
    cast.click(cast.item("Chip", text="booming"))
    assert not cast.item("Chip", text="warm").isEnabled()
    cast.click(cast.item("Chip", text="creaky"))
    after_answers(cast)
    assert stored(cast).phases[0].design.timbre.value == (Timbre.HOLLOW, Timbre.BOOMING)


def test_a_locked_voice_stays_and_says_so(cast) -> None:
    open_one(cast, "virginia-otis")
    cast.click(cast.item("Switch", label="Lock this voice"))
    after_answers(cast)
    assert stored(cast).voice_locked
    assert "This voice is locked" in cast.words()
    assert not cast.items("Button", text="Find another voice")


def test_another_voice_is_found_and_heard_without_being_asked_again(cast, monkeypatch) -> None:
    heard = listen_in(cast, monkeypatch)
    open_one(cast, "virginia-otis")
    before = stored(cast).voices
    cast.click(cast.item("Button", text="Find another voice"))
    wait_until(lambda: heard, "the new voice")
    assert stored(cast).voices != before


def test_a_character_says_a_line_of_their_own_or_any_words(cast, monkeypatch) -> None:
    said = []
    client = type(cast.served.client)
    original = client.audition

    def audition(*args, **options):
        said.append(options)
        return original(*args, **options)

    monkeypatch.setattr(client, "audition", audition)
    open_one(cast, "hiram-otis")
    panel = cast.item("CharacterPanel")
    cast.click(cast.item("PlayButton", inside=panel, size="large"))
    wait_until(lambda: said, "the question")
    after_answers(cast)
    own = person(cast).audition.ownLine
    assert own != "A line of their own from the book"
    cast.click(cast.item("TextArea", label="Words to speak"))
    cast.type("Good morning")
    cast.press(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    wait_until(lambda: len(said) == 2, "the other words")
    assert said[1]["text"] == "Good morning"
    # Somebody else begins with an empty field.
    open_one(cast, "virginia-otis")
    assert cast.item("TextArea", label="Words to speak").property("text") == ""


def listen_in(window: SampledWindow, monkeypatch) -> list[str]:
    """Note what is played instead of playing it."""
    heard: list[str] = []
    speaker = type(window.hub.loudspeaker)
    monkeypatch.setattr(speaker, "play", lambda _, track: heard.append(track.id))
    return heard


def test_space_plays_whoever_the_keyboard_is_on(cast, monkeypatch) -> None:
    heard = listen_in(cast, monkeypatch)
    cast.item("CastList").take()
    cast.press(Qt.Key.Key_Down)
    cast.press(Qt.Key.Key_Space)
    assert heard == ["audition virginia-otis None plain "]


def test_a_voice_changes_during_the_book(cast) -> None:
    open_one(cast, "virginia-otis")
    assert "One voice from beginning to end." in cast.words()
    cast.click(cast.item("Button", text="Let it change during the book"))
    after_answers(cast)
    assert "At first" in cast.words()
    timeline = person(cast).timeline
    assert timeline.open == 1
    cast.click(cast.item("QQuickButton", inside=cast.item("PhaseEditor")))
    field = cast.item("TextField", label="Name of this stretch")
    cast.click(field)
    cast.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    cast.type("Duchess")
    cast.press(Qt.Key.Key_Return)
    after_answers(cast)
    timeline.beginInChapter(6)
    wait_until(lambda: len(timeline.paragraphs) > 1, "the paragraphs")
    timeline.beginAtParagraph(timeline.paragraphs[1]["value"])
    timeline.setGlide(True)
    after_answers(cast)
    (phase,) = stored(cast).phases
    assert (phase.label, phase.chapter, phase.glide) == ("Duchess", 6, True)
    assert phase.paragraph == timeline.paragraphs[1]["value"]
    cast.click(cast.item("Button", text="Remove this change"))
    after_answers(cast)
    assert stored(cast).phases == ()


def test_news_about_the_book_do_not_disturb_somebody_who_is_typing(cast) -> None:
    open_one(cast, "sir-simon")
    cast.click(cast.item("QQuickButton", inside=cast.item("PhaseEditor")))
    field = cast.item("TextField", label="Name of this stretch")
    cast.click(field)
    cast.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    cast.type("Dread")
    person(cast).changed.emit()
    cast.type("ful")
    assert field.property("text") == "Dreadful"


def test_the_arrow_keys_go_through_the_stretches_of_a_life(cast) -> None:
    open_one(cast, "sir-simon")
    first, second = person(cast).timeline.stretches
    assert (first["label"], second["label"]) == ("Terrible", "Weary")
    line = cast.item("VoiceTimeline")
    stretch = cast.items("QQuickButton", inside=line, index=0)[0]
    stretch.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    before = attribute(cast, "energy").property("words")
    cast.press(Qt.Key.Key_Right)
    assert person(cast).timeline.open == 1
    assert attribute(cast, "energy").property("words") != before


def test_names_and_part_are_corrected_in_a_dialog(cast) -> None:
    open_one(cast, "mrs-umney")
    cast.click(cast.item("Button", text="Edit names and part"))
    cast.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    cast.type("Eliza Umney")
    cast.press(Qt.Key.Key_Return)
    after_answers(cast)
    assert stored(cast).name == "Eliza Umney"
    assert "Eliza Umney" in cast.words()


def test_two_entries_for_one_person_become_one(cast) -> None:
    lines = stored(cast, "washington-otis").line_count + stored(cast, "hiram-otis").line_count
    open_one(cast, "washington-otis")
    box = cast.item("MergeBox")
    box.setProperty("keep", "hiram-otis")
    cast.settle()
    assert "All lines of Washington Otis go to Mr. Hiram B. Otis" in cast.words()
    cast.click(cast.item("Button", text="Merge"))
    wait_until(lambda: person(cast).id == "hiram-otis", "the other one")
    after_answers(cast)
    assert stored(cast, "washington-otis") is None
    assert stored(cast, "hiram-otis").line_count == lines
    assert "are now one person." in cast.words()


def test_the_story_can_be_told_by_somebody_in_it(cast) -> None:
    open_one(cast, "narrator")
    cast.recitara.bridge.book.cast.setTeller("mrs-umney")
    after_answers(cast)
    assert cast.served.client.cast(GHOST).value.narrator_is == "mrs-umney"
    assert cast.item("Select", label="The story is told by").property("value") == "mrs-umney"


def test_a_cast_is_saved_and_brought_into_another_book(cast, tmp_path) -> None:
    file = tmp_path / "ghosts"
    transfer = cast.recitara.bridge.book.cast.transfer
    transfer.save(QUrl.fromLocalFile(str(file)).toString())
    wait_until(lambda: (tmp_path / "ghosts.cast.zip").exists(), "the file")
    wait_until(lambda: "The cast is saved as ghosts.cast.zip." in cast.words(), "the news")

    cast.hub.navigation.go(Place("book", "the-yellow-wallpaper", "cast"))
    wait_until(lambda: "Nobody is on stage yet" in cast.words(), "the empty page")
    cast.click(cast.item("Button", text="Bring voices from another book"))
    dropped = QMimeData()
    dropped.setUrls([QUrl.fromLocalFile(str(tmp_path / "ghosts.cast.zip"))])
    cast.recitara.bridge.book.cast.transfer.bringFile(dropped.urls()[0].toString())
    wait_until(lambda: "Voices from the other book" in cast.words(), "the report")
    assert "The voice from the other book." in cast.words()
    cast.click(cast.item("Button", text="Done"))
    wait_until(lambda: "Sir Simon de Canterville" in cast.words(), "the cast")


def test_voices_come_from_another_book_of_the_library(cast) -> None:
    cast.click(cast.item("Button", text="Bring voices from another book"))
    wait_until(lambda: "The Adventures of Sherlock Holmes" in cast.words(), "the books")
    cast.settle()
    cast.click(cast.item("ListRow", label="The Adventures of Sherlock Holmes"))
    wait_until(lambda: "Voices from the other book" in cast.words(), "the report")
    assert "from the other book will be heard again." in cast.words()


def test_a_file_that_holds_no_cast_is_explained(cast, tmp_path) -> None:
    wrong = tmp_path / "holiday.json"
    wrong.write_text("{", encoding="utf-8")
    cast.click(cast.item("Button", text="Bring voices from another book"))
    cast.recitara.bridge.book.cast.transfer.bringFile(QUrl.fromLocalFile(str(wrong)).toString())
    wait_until(lambda: "The voices could not be brought here" in cast.words(), "the reason")


# ---- three hundred people ----


@pytest.fixture
def novel(window) -> SampledWindow:
    """The cast of a very long novel."""
    window.window.resize(1440, 900)
    client = window.served.client
    client.replace_cast(NOVEL, crowd(300), based_on=client.cast(NOVEL).version)
    window.show("cast", NOVEL)
    assert len(people(window)) == 300
    return window


def people(window: SampledWindow) -> list[str]:
    """Everybody in the list, whether made or not."""
    return [row["character"] for row in window.recitara.bridge.book.cast.people.rows]


def in_view(window: SampledWindow) -> dict[str, float]:
    """Everybody who can be seen in the list, and at which height."""
    stage = window.item("CastList")
    tops = {e: e.mapToItem(stage, QPointF(0, 0)).y() for e in window.items("CastEntry")}
    return {
        entry.property("character"): top
        for entry, top in tops.items()
        if top < stage.height() and top + entry.height() > 0
    }


def turn_the_wheel(window: SampledWindow, clicks: int) -> None:
    at = window.item("CastList").mapToScene(QPointF(200, 300))
    turn = QPoint(0, 120 * clicks)
    event = QWheelEvent(
        at,
        at,
        QPoint(),
        turn,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QCoreApplication.sendEvent(window.window, event)
    window.window.grabWindow()


def test_only_those_near_the_view_are_made(novel) -> None:
    """Three hundred rows at once would keep the window from answering for seconds."""
    wait_until(lambda: not novel.item("LongList").property("busy"), "the rows after the view")
    assert len(novel.items("CastEntry")) < 30
    novel.item("CastList").take()
    novel.press(Qt.Key.Key_End)
    wait_until(lambda: not novel.item("LongList").property("busy"), "the rows before the view")
    # Whoever has the keyboard stays, too.
    assert len(novel.items("CastEntry")) < 40
    assert people(novel)[-1] in in_view(novel)


def test_nothing_jumps_while_somebody_scrolls(novel) -> None:
    """Above the view nobody has been made yet, so their height is only a guess."""
    novel.item("CastList").take()
    novel.press(Qt.Key.Key_End)
    step = 40 * QGuiApplication.styleHints().wheelScrollLines()
    for clicks in (*[1] * 40, *[-1] * 20):
        before = in_view(novel)
        turn_the_wheel(novel, clicks)
        after = in_view(novel)
        moved = {round(after[one] - before[one], 1) for one in before.keys() & after.keys()}
        assert moved == {step * clicks}


def test_the_arrow_keys_go_on_from_somebody_who_is_out_of_view(novel) -> None:
    novel.item("CastList").take()
    novel.press(Qt.Key.Key_Down)
    turn_the_wheel(novel, -60)
    assert people(novel)[1] not in in_view(novel)
    novel.press(Qt.Key.Key_Down)
    assert person(novel).id == people(novel)[2]
    assert people(novel)[2] in in_view(novel)


def test_the_tab_key_finds_whoever_is_open_wherever_they_are(novel) -> None:
    novel.show("cast", NOVEL, people(novel)[200])
    novel.press(Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    assert people(novel)[200] not in in_view(novel)
    novel.press(Qt.Key.Key_Tab)  # what to show
    novel.press(Qt.Key.Key_Tab)
    assert novel.window.activeFocusItem().property("label") == person(novel).name
    assert people(novel)[200] in in_view(novel)


def test_the_way_back_to_the_search_is_free(novel) -> None:
    """What comes into view on the way must not lead back to whoever is open."""
    novel.show("cast", NOVEL, people(novel)[200])
    novel.item("CastList").take()
    for _ in range(2):
        novel.press(Qt.Key.Key_Backtab)
    focused = novel.window.activeFocusItem()
    assert focused in novel.items(inside=novel.item("SearchField", label="Find a character"))
    assert novel.item("CastList").property("contentY") < 100


def test_a_search_keeps_the_field_in_view(novel) -> None:
    """Whoever is open goes out of view when everybody is back, and stays there."""
    who = people(novel)[40]
    novel.show("cast", NOVEL, who)
    novel.press(Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    novel.type(person(novel).name)
    assert who in in_view(novel)
    novel.press(Qt.Key.Key_Escape)
    assert len(people(novel)) == 300
    assert novel.item("CastList").property("contentY") == 0


def test_somebody_opened_from_elsewhere_is_in_sight(novel) -> None:
    novel.show("text", NOVEL)
    who = people(novel)[250]
    novel.show("cast", NOVEL, who)
    wait_until(lambda: who in in_view(novel), "whoever was opened")


def test_a_list_that_folds_keeps_its_place(novel) -> None:
    novel.window.resize(960, 640)
    novel.settle()
    turn_the_wheel(novel, -90)
    novel.settle()
    who, before = sorted(in_view(novel).items(), key=itemgetter(1))[2]
    open_one(novel, who)
    assert novel.item("CastList").property("slim")
    assert in_view(novel)[who] == pytest.approx(before, abs=2)
    novel.press(Qt.Key.Key_Escape)
    assert not novel.item("CastList").property("slim")
    assert who in in_view(novel)


@pytest.mark.parametrize("size", [1.0, 1.3])
def test_everything_about_somebody_fits_into_a_small_window(open_window, size: float) -> None:
    sample = open_window(text_scale=size)
    sample.window.resize(*SMALL)
    for attribute in ("timbre", "age", "gender", "accent"):
        sample.show("cast", GHOST, "sir-simon", attribute)
        assert not nameless(sample)
        assert not sticking_out(sample)
