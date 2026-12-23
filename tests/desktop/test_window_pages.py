"""What every page owes everybody. A new page is covered as soon as it is in the list."""

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QAccessible, QImage, QPalette
from PySide6.QtWidgets import QApplication
from sampled import SampledWindow, wait_until

from recitara.desktop.model.settings import Group

PAGES = ("library", "new", "settings", "text", "cast", "script", "make", "listen", "gallery")
SMALL = (900, 600)


def nameless(sample: SampledWindow) -> list[str]:
    """Things the keyboard reaches that a screen reader could not name."""
    found = []
    for item in sample.items():
        if not item.activeFocusOnTab() or not item.isEnabled():
            continue
        spoken = QAccessible.queryAccessibleInterface(item)
        if spoken is None or not spoken.text(QAccessible.Text.Name).strip():
            found.append(item.metaObject().className())
    return found


def sticking_out(sample: SampledWindow) -> list[str]:
    """Things that begin inside of the window and end to the right of it."""
    sample.window.grabWindow()  # Now everything has found its place.
    width = sample.window.width()
    return [
        f"{item.metaObject().className()} {item.property('text') or ''}"
        for item in sample.items()
        if item.width() > 1
        and item.mapToScene(QPointF(0, 0)).x() < width
        and item.mapToScene(QPointF(item.width(), 0)).x() > width + 1
    ]


@pytest.mark.parametrize("size", [1.0, 1.3])
@pytest.mark.parametrize("page", PAGES)
def test_a_page_works_in_a_small_window_and_for_everybody(
    open_window, page: str, size: float
) -> None:
    sample = open_window(theme="dark", text_scale=size)
    sample.window.resize(*SMALL)
    sample.show(page, "the-canterville-ghost")
    assert not nameless(sample)
    assert not sticking_out(sample)


@pytest.mark.parametrize("size", [1.0, 1.3])
@pytest.mark.parametrize("group", list(Group))
def test_so_does_every_group_of_the_settings_with_letters_of_any_size(
    open_window, group: Group, size: float
) -> None:
    sample = open_window(text_scale=size)
    sample.window.resize(*SMALL)
    sample.show("settings", part=group)
    assert not nameless(sample)
    assert not sticking_out(sample)


def test_these_checks_find_what_they_look_for(window) -> None:
    button = window.item("Button", text="Record the rest")
    assert not sticking_out(window)
    button.setProperty("text", "Record the rest of this very long book " * 9)
    window.settle()
    assert sticking_out(window)
    button.setProperty("text", "")
    assert nameless(window)


def test_system_colours_follow_the_desktop_while_the_window_is_open(app, open_window) -> None:
    sample = open_window(theme="desktop")
    sample.show("library")
    before = QApplication.palette()
    changed = QPalette(before)
    changed.setColor(QPalette.ColorRole.Window, "#203040")
    changed.setColor(QPalette.ColorRole.Base, "#102030")
    changed.setColor(QPalette.ColorRole.WindowText, "#ffffff")
    try:
        QApplication.setPalette(changed)
        wait_until(lambda: sample.window.color().name() == "#203040", "the new colour")
    finally:
        QApplication.setPalette(before)


def test_a_book_shows_its_own_cover_and_a_new_one_when_it_changes(window, tmp_path) -> None:
    def picture(colour: str) -> str:
        image = QImage(20, 30, QImage.Format.Format_RGB32)
        image.fill(colour)
        file = tmp_path / f"{colour.strip('#')}.png"
        assert image.save(str(file))
        return str(file)

    def middle_of_the_cover() -> str:
        cover = window.items("Cover")[0]
        place = cover.mapToScene(QPointF(cover.width() / 2, cover.height() / 3)).toPoint()
        return window.window.grabWindow().pixelColor(place).name()

    for colour in ("#ff0000", "#0000ff"):
        window.served.client.set_cover("the-canterville-ghost", picture(colour))
        wait_until(lambda wanted=colour: middle_of_the_cover() == wanted, f"a {colour} cover")
