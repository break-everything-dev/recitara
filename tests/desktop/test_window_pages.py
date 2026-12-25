"""What every page owes everybody. A new page is covered as soon as it is in the list."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QAccessible, QImage, QPalette
from PySide6.QtWidgets import QApplication
from sampled import SampledWindow, wait_until

from recitara.desktop.model.book_settings import GROUPS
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


def test_these_checks_find_what_they_look_for(window) -> None:
    button = window.item("Button", text="Record the rest")
    assert not sticking_out(window)
    button.setProperty("text", "Record the rest of this very long book " * 9)
    window.settle()
    assert sticking_out(window)
    button.setProperty("text", "")
    assert nameless(window)


@pytest.fixture
def other_colours() -> Iterator[Callable[[], None]]:
    """Choose other colours for the desktop, and the old ones again after the test."""
    before = QApplication.palette()

    def choose() -> None:
        changed = QPalette(before)
        changed.setColor(QPalette.ColorRole.Window, "#203040")
        changed.setColor(QPalette.ColorRole.Base, "#102030")
        changed.setColor(QPalette.ColorRole.WindowText, "#ffffff")
        QApplication.setPalette(changed)

    yield choose
    QApplication.setPalette(before)


def test_system_colours_follow_the_desktop_while_the_window_is_open(
    open_window, other_colours
) -> None:
    sample = open_window(theme="desktop")
    sample.show("library")
    heard: list[bool] = []
    sample.hub.appearance.changed.connect(lambda: heard.append(True))
    other_colours()
    wait_until(lambda: sample.window.color().name() == "#203040", "the new colour")
    assert len(heard) == 1, "worked out more often than needed"


def test_a_window_that_was_closed_does_not_follow_the_desktop_any_more(
    open_window, other_colours
) -> None:
    closed = open_window(theme="desktop")
    closed.show("library")
    closed.close()
    heard: list[bool] = []
    closed.hub.appearance.changed.connect(lambda: heard.append(True))
    other_colours()
    still_open = open_window(theme="desktop")
    still_open.show("library")
    assert not heard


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


# The rest only looks, and shares a window for each size of letters. It stands last, so that no
# other test has a second window beside its own.


@pytest.fixture(scope="module", params=[1.0, 1.3])
def small_window(request: pytest.FixtureRequest, lasting_window) -> Iterator[SampledWindow]:
    with lasting_window(theme="dark", text_scale=request.param) as sample:
        sample.window.resize(*SMALL)
        yield sample


@pytest.mark.parametrize("page", PAGES)
def test_a_page_works_in_a_small_window_and_for_everybody(
    small_window, qt_messages, page: str
) -> None:
    small_window.show(page, "the-canterville-ghost")
    assert not nameless(small_window)
    assert not sticking_out(small_window)
    assert not qt_messages


@pytest.mark.parametrize("group", list(Group))
def test_so_does_every_group_of_the_settings(small_window, qt_messages, group: Group) -> None:
    small_window.show("settings", part=group)
    assert not nameless(small_window)
    assert not sticking_out(small_window)
    assert not qt_messages


@pytest.mark.parametrize(
    ("page", "part", "button"),
    [
        ("make", "", "Choose chapters…"),
        ("make", "", "Record it all again…"),
        ("settings", "voices", "Try your own words…"),
    ],
)
def test_so_does_what_opens_on_top_of_a_page(
    small_window, qt_messages, page: str, part: str, button: str
) -> None:
    small_window.show(page, "the-canterville-ghost", part)
    small_window.click(small_window.items("Button", text=button)[0])
    assert not nameless(small_window)
    assert not sticking_out(small_window)
    small_window.press(Qt.Key.Key_Escape)
    assert not qt_messages


def test_so_do_the_settings_most_people_never_open(small_window, qt_messages) -> None:
    small_window.show("make", "the-canterville-ghost")
    for group in GROUPS:
        small_window.click(small_window.item("Words", text=group.title))
    assert len(small_window.items("SettingField")) == sum(len(g.settings) for g in GROUPS)
    assert not nameless(small_window)
    assert not sticking_out(small_window)
    assert not qt_messages
