"""What closing the window means, and what goes on without it."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from sampled import SampledWindow, wait_until

from recitara.desktop.model.closing import Farewell, on_close, on_quit
from recitara.desktop.notifications import Notifications
from recitara.desktop.preferences import OnClose, PreferenceStore

GHOST = "the-canterville-ghost"


@pytest.mark.parametrize(
    ("setting", "working", "has_tray", "farewell"),
    [
        (OnClose.KEEP, False, True, Farewell.HIDE),
        (OnClose.KEEP, True, False, Farewell.MINIMISE),
        (OnClose.KEEP_WHILE_WORKING, True, True, Farewell.HIDE),
        (OnClose.KEEP_WHILE_WORKING, True, False, Farewell.MINIMISE),
        (OnClose.KEEP_WHILE_WORKING, False, True, Farewell.QUIT),
        (OnClose.QUIT, True, True, Farewell.ASK),
        (OnClose.QUIT, False, True, Farewell.QUIT),
    ],
)
def test_closing_means_what_the_user_has_set(setting, working, has_tray, farewell) -> None:
    assert on_close(setting, working=working, has_tray=has_tray) is farewell


def test_quitting_asks_only_if_work_would_be_stopped() -> None:
    assert on_quit(working=True) is Farewell.ASK
    assert on_quit(working=False) is Farewell.QUIT


@pytest.fixture
def told(monkeypatch) -> list[tuple[str, str, str]]:
    """The notifications that the desktop would have shown."""
    shown: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        Notifications, "tell", lambda _, title, text, book="": shown.append((title, text, book))
    )
    return shown


@pytest.fixture
def left(monkeypatch) -> list[bool]:
    """Whether the program has ended."""
    gone: list[bool] = []
    monkeypatch.setattr(QApplication, "quit", lambda *_: gone.append(True))
    return gone


def close(sample: SampledWindow) -> None:
    """Press the button in the title bar."""
    QApplication.sendEvent(sample.window, QCloseEvent())
    sample.settle()


def test_ctrl_w_closes_as_set_and_ctrl_q_quits(open_window, told, left) -> None:
    sample = open_window(has_tray=True, on_close=OnClose.KEEP)
    sample.show("library")
    sample.press(Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)
    assert not sample.window.isVisible()
    assert not left
    sample.recitara.keeper.show()
    sample.press(Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
    assert left


def test_with_nothing_to_do_closing_quits(open_window, told, left) -> None:
    sample = open_window(has_tray=True)
    sample.show("library")
    close(sample)
    assert left
    assert not told


def test_while_a_book_is_being_made_the_window_goes_to_the_tray(open_window, told, left) -> None:
    sample = open_window("recording", has_tray=True)
    sample.show("library")
    keeper = sample.recitara.keeper
    close(sample)
    assert not left
    assert not sample.window.isVisible()
    assert keeper.tray.icon.isVisible()
    assert keeper.tray.icon.toolTip().startswith("Recording “The Canterville Ghost”, ")
    ((title, text, _),) = told
    assert title == "Recitara goes on in the background"
    assert "Recording “The Canterville Ghost”" in text
    keeper.show()
    assert sample.window.isVisible()
    assert not keeper.tray.icon.isVisible()
    close(sample)
    assert len(told) == 1, "it says so only once"


def test_once_the_work_is_done_it_does_not_stay_for_ever(open_window, told, left) -> None:
    sample = open_window("recording", has_tray=True)
    sample.show("library")
    keeper = sample.recitara.keeper
    close(sample)
    assert not keeper._linger.isActive()
    sample.hub.jobs.cancel_all(sample.hub.jobs.active, told.append)
    wait_until(keeper._linger.isActive, "the end of the work")
    keeper.show()
    assert not keeper._linger.isActive(), "somebody is here again"
    close(sample)
    assert left


def test_without_a_tray_the_window_is_minimised_so_that_nobody_loses_it(
    open_window, told, left
) -> None:
    sample = open_window("recording", has_tray=False)
    sample.show("library")
    close(sample)
    assert sample.window.windowStates() & Qt.WindowState.WindowMinimized
    assert sample.window.isVisible(), "or no list of windows has it"
    assert "minimised" in told[0][1]
    sample.recitara.come_forward("")
    assert not sample.window.windowStates() & Qt.WindowState.WindowMinimized


def test_a_tray_that_vanishes_does_not_take_the_window_along(open_window, told) -> None:
    sample = open_window(has_tray=True, on_close=OnClose.KEEP)
    sample.show("library")
    close(sample)
    sample.has_tray = False
    sample.recitara.keeper._do_not_get_lost()
    assert sample.window.windowStates() & Qt.WindowState.WindowMinimized


def test_the_tray_icon_can_stay_while_the_window_is_open(open_window) -> None:
    sample = open_window(has_tray=True)
    sample.show("settings", part="window")
    tray = sample.recitara.keeper.tray.icon
    assert not tray.isVisible()
    sample.click(sample.item("Switch", label="Always show the icon in the system tray"))
    assert tray.isVisible()


def test_quitting_during_work_asks_and_offers_to_go_on(open_window, told, left) -> None:
    sample = open_window("recording", has_tray=True)
    sample.show("library")
    sample.press(Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
    assert "Recitara is still at work" in sample.words()
    assert "Recording “The Canterville Ghost”" in sample.words()
    sample.click(sample.item("Button", text="Cancel"))
    assert sample.window.isVisible()
    sample.press(Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
    sample.click(sample.item("Button", text="Go on in the background"))
    assert not sample.window.isVisible()
    assert not left
    assert sample.hub.jobs.active


def test_stopping_and_quitting_stops_the_work_first(open_window, told, left) -> None:
    sample = open_window("recording")
    sample.show("library")
    sample.press(Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
    sample.click(sample.item("Button", text="Stop and quit"))
    wait_until(lambda: left, "the end")
    (job,) = sample.served.client.jobs(GHOST)
    assert sample.served.client.finish(job.id).state == "cancelled"


def test_the_end_of_the_session_is_not_held_up(open_window, left, monkeypatch) -> None:
    class Ending:
        ending = True

    sample = open_window("recording", on_close=OnClose.QUIT)
    sample.show("library")
    monkeypatch.setattr(sample.recitara.keeper, "_session", Ending())
    close(sample)
    assert left


def test_finished_work_is_announced_and_a_click_opens_the_book(open_window, told) -> None:
    sample = open_window(has_tray=True, on_close=OnClose.KEEP, explained_background=True)
    sample.show("library")
    close(sample)
    sample.served.client.render(GHOST, chapters=[2])
    wait_until(lambda: told, "the announcement")
    title, text, book = told[0]
    assert title == "“The Canterville Ghost” is recorded"
    assert text
    sample.recitara.keeper.notifications.clicked.emit(book)
    sample.settle()
    assert sample.window.isVisible()
    assert sample.hub.navigation.place.book == GHOST


def test_nothing_is_announced_to_somebody_who_is_looking(open_window, told) -> None:
    sample = open_window()
    sample.show("library")
    wait_until(sample.window.isActive, "the focus")
    job = sample.served.client.render(GHOST, chapters=[2])
    wait_until(lambda: (j := sample.hub.jobs.latest(GHOST)) and j.finished, "the end")
    assert sample.hub.jobs.latest(GHOST).id == job.id
    assert not told


def test_the_window_comes_back_where_it_was(open_window, tmp_path) -> None:
    sample = open_window()
    sample.show("library")
    sample.window.setGeometry(40, 60, 900, 640)
    sample.settle()
    sample.recitara.keeper._remember_place()
    place = PreferenceStore(tmp_path / "home" / "window.json").value.place
    assert (place.x, place.y, place.width, place.height) == (40, 60, 900, 640)


def test_a_damaged_file_of_settings_means_the_usual_ones(tmp_path) -> None:
    file = tmp_path / "window.json"
    file.write_text("{", encoding="utf-8")
    assert PreferenceStore(file).value.on_close is OnClose.KEEP_WHILE_WORKING
