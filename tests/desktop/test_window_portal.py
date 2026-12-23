"""File dialogs come from the desktop, where Qt needs a hint for it."""

import os
import sys
from pathlib import Path

import pytest

from recitara.desktop.portal import desktop_dialogs

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="other systems need no hint"
)
VARIABLE = "QT_QPA_PLATFORMTHEME"


@pytest.fixture
def data(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("XDG_DATA_DIRS", f"/nowhere:{tmp_path}")
    monkeypatch.delenv(VARIABLE, raising=False)
    return tmp_path


def install_portal(data: Path) -> None:
    service = data / "dbus-1/services/org.freedesktop.portal.Desktop.service"
    service.parent.mkdir(parents=True)
    service.touch()


def test_qt_is_told_about_the_portal_only_while_it_starts(data: Path) -> None:
    install_portal(data)
    with desktop_dialogs():
        assert os.environ[VARIABLE] == "xdgdesktopportal"
    assert VARIABLE not in os.environ


def test_without_a_portal_qt_draws_its_own_dialogs(data: Path) -> None:
    with desktop_dialogs():
        assert VARIABLE not in os.environ


def test_what_the_user_has_set_is_left_alone(data: Path, monkeypatch) -> None:
    install_portal(data)
    monkeypatch.setenv(VARIABLE, "gtk3")
    with desktop_dialogs():
        assert os.environ[VARIABLE] == "gtk3"
    assert os.environ[VARIABLE] == "gtk3"
