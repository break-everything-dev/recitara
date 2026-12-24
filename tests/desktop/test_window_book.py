"""An open book: its spine, its parts, and the way back."""

from PySide6.QtCore import Qt
from sampled import wait_until

from recitara.contract.requests import ProjectPatch
from recitara.desktop.model.cover import binding_for

GHOST = "the-canterville-ghost"


def test_the_spine_says_what_waits_in_every_part(window) -> None:
    window.show("cast", GHOST)
    wait_until(lambda: "12 voices" in window.words(), "the cast")
    said = window.words()
    for status in ("7 chapters", "lines to check", "2 of 7 recorded", "2 lines to hear"):
        assert status in said


def test_the_window_takes_on_the_colours_of_the_book_and_gives_them_back(window) -> None:
    theirs = binding_for("The Canterville Ghost").cloth.ground.hex
    window.show("text", GHOST)
    assert window.hub.appearance.colours["cloth"].name() == theirs
    window.press(Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier)
    assert window.hub.appearance.colours["cloth"].name() != theirs


def test_the_parts_are_turned_to_by_click_and_by_keyboard(window) -> None:
    window.show("text", GHOST)
    window.click(window.item("SpineTab", text="Script"))
    assert window.hub.navigation.place.section == "script"
    window.press(Qt.Key.Key_5, Qt.KeyboardModifier.ControlModifier)
    assert window.hub.navigation.place.section == "listen"


def test_every_page_has_a_key(window) -> None:
    pages = {Qt.Key.Key_Comma: "settings", Qt.Key.Key_N: "new", Qt.Key.Key_L: "library"}
    for key, page in pages.items():
        window.press(key, Qt.KeyboardModifier.ControlModifier)
        assert window.hub.navigation.place.page == page


def test_back_leads_where_we_came_from(window) -> None:
    window.show("text", GHOST)
    window.press(Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier)
    window.press(Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
    assert window.hub.navigation.place.section == "text"
    window.press(Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
    assert window.hub.navigation.place.page == "library"


def test_another_book_replaces_the_open_one(window) -> None:
    window.show("text", GHOST)
    window.show("text", "middlemarch")
    wait_until(lambda: "86 chapters" in window.words(), "the other book")
    assert window.window.title() == "Middlemarch – Recitara"


def test_a_changed_title_shows_on_the_spine_at_once(window) -> None:
    window.show("text", GHOST)
    metadata = window.served.client.project(GHOST).metadata
    changed = metadata.model_copy(update={"title": "The Ghost"})
    window.served.client.update_project(GHOST, ProjectPatch(metadata=changed))
    wait_until(lambda: window.window.title() == "The Ghost – Recitara", "the new title")
