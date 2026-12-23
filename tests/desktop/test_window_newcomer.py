"""Somebody whom the reading missed is added where one notices: at their line, or in the cast."""

import pytest
from PySide6.QtCore import QMetaObject, Qt
from sampled import SampledWindow, wait_until
from test_window_script import GHOST, UNSURE, line, page, script

from recitara.desktop.model.script_notes import NEWCOMER
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender

GIVE = "Add, and give them the line"


@pytest.fixture
def ghost(window) -> SampledWindow:
    window.window.resize(1440, 900)
    window.show("script", GHOST, "0")
    wait_until(lambda: page(window).set, "the chapter")
    window.settle()
    return window


def field(sample: SampledWindow, label: str):
    return sample.item("TextField", label=label)


def asked(sample: SampledWindow) -> bool:
    return any(item.isVisible() for item in sample.items("Button", text="Cancel"))


def fill_in(sample: SampledWindow, name: str, voice: str, age: str = "") -> None:
    wait_until(lambda: asked(sample), "the form")
    sample.type(name)  # The keyboard is in the first field already.
    sample.click(sample.option(voice))
    if age:
        sample.click(field(sample, "Age"))
        sample.type(age)


def test_at_the_end_of_the_list_of_speakers_stands_somebody_new(ghost) -> None:
    page(ghost).choose(UNSURE)
    ghost.settle()
    (speakers,) = (item for item in ghost.items("Select") if item.property("label") == "Who speaks")
    options = speakers.property("options")
    assert options[-1] == {"value": NEWCOMER, "text": "Somebody new…"}
    assert NEWCOMER not in [option["value"] for option in options[:-1]]
    page(ghost).edit()  # The keyboard goes to who speaks.
    ghost.settle()
    ghost.press(Qt.Key.Key_Space)
    ghost.press(Qt.Key.Key_End)
    ghost.press(Qt.Key.Key_Return)
    fill_in(ghost, "Lady Agatha", "A woman", "71")
    assert "family doctor" in ghost.words(), "it says about which line it is"
    ghost.click(ghost.item("Button", text=GIVE))
    wait_until(lambda: not asked(ghost), "the end of the form")
    said = line(ghost, UNSURE)
    assert (said.speaker, said.speaker_basis) == ("lady-agatha", Basis.USER)
    agatha = ghost.served.client.character(GHOST, "lady-agatha").value
    assert (agatha.design.gender.value, agatha.design.age.value) == (Gender.FEMALE, 71)
    assert agatha.voices
    assert page(ghost).note.line["name"] == "Lady Agatha"
    assert "Lady Agatha" in [item.property("name") for item in ghost.items("ScriptName")]
    ghost.click(ghost.item("Link", text="Open the voice"))
    place = ghost.hub.navigation.place
    assert (place.section, place.part) == ("cast", "lady-agatha")


def test_the_menu_of_a_line_offers_it_and_the_next_change_builds_on_it(ghost) -> None:
    page(ghost).reach(UNSURE)
    page(ghost).giveToNewcomer()
    fill_in(ghost, "Ben", "A child")
    ghost.press(Qt.Key.Key_Tab)
    QMetaObject.invokeMethod(ghost.item("Button", text=GIVE), "click")
    # Somebody quick goes on before the service has answered. Nothing may get in its way.
    page(ghost).note.show(None)
    before = next(s for s in page(ghost).view.script.segments if s.id == "c0-p9-s1")
    page(ghost).choose(before.id)
    page(ghost).note.direct("loudness", "whisper")
    ghost.settle(0.3)
    assert line(ghost, UNSURE).speaker == "ben"
    assert line(ghost, before.id).delivery.loudness.value == "whisper"
    assert not [n for n in ghost.hub.notices.rows.rows if n["problem"]]


def test_what_was_typed_stays_if_they_cannot_join(ghost) -> None:
    before = script(ghost)
    page(ghost).reach(UNSURE)
    page(ghost).giveToNewcomer()
    fill_in(ghost, "virginia otis", "A child", "15")
    ghost.press(Qt.Key.Key_Return)
    wait_until(lambda: "in the cast already" in ghost.words(), "the reason")
    assert field(ghost, "Name").property("text") == "virginia otis"
    assert field(ghost, "Age").property("text") == "15"
    assert script(ghost) == before
    ghost.press(Qt.Key.Key_Escape)
    page(ghost).giveToNewcomer()
    ghost.settle()
    assert field(ghost, "Name").property("text") == ""
    assert "in the cast already" not in ghost.words()


def test_a_character_is_added_on_the_page_of_the_cast(window) -> None:
    window.window.resize(1440, 900)
    window.show("cast", GHOST)
    window.click(window.item("Button", text="Add a character"))
    add = window.item("Button", text="Add to the cast")
    assert not add.property("enabled")
    fill_in(window, "The gardener", "A man", "a")
    assert not add.property("enabled"), "an age is a number"
    window.press(Qt.Key.Key_Backspace)
    window.click(add)
    wait_until(lambda: not asked(window), "the end of the form")
    window.settle(0.3)
    assert window.recitara.bridge.book.cast.person.name == "The gardener"
    assert window.served.client.character(GHOST, "the-gardener").value.voices
