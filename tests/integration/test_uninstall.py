"""Recitara can be taken off a computer, and nothing that is not its own goes with it."""

import re
import sys
from pathlib import Path

import pytest
from filelock import FileLock
from terminal import Run, ok

from recitara.project import belongings
from recitara.project.belongings import books, everything_else
from recitara.project.config import ConfigStore

SOURCE = Path(__file__).parents[2] / "src" / "recitara"


@pytest.fixture(autouse=True)
def _own_places(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Menu and cache of a person who does not exist."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(belongings, "user_cache_path", lambda: tmp_path / "cache")
    monkeypatch.setattr(belongings, "user_data_path", lambda _: tmp_path / "local")


@pytest.fixture
def home(run: Run, tmp_path: Path, book_file: Path) -> Path:
    """A data folder with a book, a key and what the program leaves by and by."""
    folder = tmp_path / "home"
    ok(run("new", book_file))
    ok(run("config", "key", "cloud", stdin="sk-1\n"))
    for name in ("models", "sounds", "engines", "logs"):
        (folder / name).mkdir(exist_ok=True)
        (folder / name / "file.bin").write_bytes(bytes(2_000_000))
    (folder / "holiday.txt").write_text("not ours")
    (belongings.window_cache() / "recitara").mkdir(parents=True)
    return folder


def test_everything_goes_but_the_books(run: Run, home: Path) -> None:
    said = ok(run("uninstall", "--yes"))
    assert "voices and the listening model" in said
    assert "This stays" in said
    assert "Keys that go from the drawer: cloud." in said
    assert "The program itself is still there" in said
    assert sorted(path.name for path in home.iterdir()) == ["holiday.txt", "projects"]
    assert not belongings.window_cache().exists()
    assert "key cloud             not set" in ok(run("config"))


def test_keys_that_cannot_be_reached_are_named(
    run: Run, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ok(run("config", "key", "other", stdin="sk-2\n"))
    monkeypatch.setattr(ConfigStore, "_vault", None)
    ok(run("config", "key", "cloud", "--in-file", stdin="sk-1\n"))
    done = run("uninstall", "--yes")
    assert "Keys that go with the data folder: cloud." in ok(done)
    assert "stay in the credential store" in done.stderr
    assert "from here: other. Look there" in done.stderr


def test_the_books_go_if_asked_and_an_empty_folder_with_them(run: Run, home: Path) -> None:
    (home / "holiday.txt").unlink()
    ok(run("uninstall", "--with-books", "--yes"))
    assert not home.exists()


def test_nothing_happens_without_a_yes(run: Run, home: Path) -> None:
    before = sorted(home.rglob("*"))
    refused = run("uninstall")
    assert refused.exit_code == 1
    assert "Add --yes" in refused.stderr
    assert {path for path in before if path.suffix == ".bin"} <= set(home.rglob("*"))


def test_an_open_window_has_to_be_closed_first(run: Run, home: Path) -> None:
    with FileLock(home / ".window.lock"):
        refused = run("uninstall", "--yes")
    assert "window is open" in refused.stderr
    assert (home / "models").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="links need a right of their own there")
def test_of_a_link_only_the_link_goes(run: Run, home: Path, tmp_path: Path) -> None:
    elsewhere = tmp_path / "big-disk"
    (home / "models").rename(elsewhere)
    (home / "models").symlink_to(elsewhere)
    ok(run("uninstall", "--yes"))
    assert (elsewhere / "file.bin").exists()
    assert not (home / "models").is_symlink()


def test_the_list_knows_every_place_the_program_writes_to(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code = "\n".join(file.read_text(encoding="utf-8") for file in SOURCE.rglob("*.py"))
    named = set(re.findall(r'home_dir\(\) / "([^"]+)"', code))
    named |= set(re.findall(r'with_name\("(\.[a-z]+\.lock)"\)', code))
    assert {"models", "config.json", "catalogue", ".jobs.lock"} <= named
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    for name in named:
        (tmp_path / name).mkdir()
    assert named <= {one.path.name for one in (*books(), *everything_else())}
