"""Letting go of a book is no loss before the trash is emptied, whatever happens meanwhile."""

import errno
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from project_builders import add

from recitara.contract.errors import BusyError, NotFoundError
from recitara.files import move_folder
from recitara.ports import RecitaraError
from recitara.project.store import ProjectStore
from recitara.project.trash import Trashcan


@pytest.fixture
def store(tmp_path: Path) -> ProjectStore:
    return ProjectStore(tmp_path / "projects")


@pytest.fixture
def trash(store: ProjectStore) -> Trashcan:
    return Trashcan(SimpleNamespace(store=store))  # type: ignore[arg-type]


def test_a_book_goes_and_comes_back_as_it_was(store: ProjectStore, trash: Trashcan) -> None:
    before = add(store).manifest()
    gone = trash.discard("emma")
    assert (gone.project, gone.title, gone.author) == ("emma", "Emma", "Ann")
    assert gone.size > 100
    assert store.all() == []
    (listed,) = trash.contents().books
    assert listed == gone
    back = trash.restore(gone.entry)
    assert (back.id, back.title) == ("emma", "Emma")
    assert store.open("emma").manifest() == before
    assert trash.contents().books == ()


def test_a_book_gets_another_id_if_its_own_is_taken(store: ProjectStore, trash: Trashcan) -> None:
    add(store)
    entry = trash.discard("emma").entry
    add(store)
    assert trash.restore(entry).id == "emma-2"
    assert {p.id for p in store.all()} == {"emma", "emma-2"}


def test_folders_of_earlier_versions_and_strange_ones_are_listed(
    store: ProjectStore, trash: Trashcan
) -> None:
    add(store).root.rename(store.root / "emma-2")
    store.trash_dir.mkdir()
    shutil.move(store.root / "emma-2", store.trash_dir / "emma-2-20251203-101500-2")
    broken = store.trash_dir / "Lost and Found"
    broken.mkdir()
    (broken / "project.json").write_text("[]")
    by_entry = {book.entry: book for book in trash.contents().books}
    old = by_entry["emma-2-20251203-101500-2"]
    assert (old.project, old.discarded_at) == ("emma-2", datetime(2025, 12, 3, 10, 15, tzinfo=UTC))
    assert old.title == "Emma"
    assert by_entry["Lost and Found"].title == "Lost and Found"
    restored = trash.restore("Lost and Found")
    assert restored.id == "lost-and-found"
    assert "cannot be read" in restored.problem


def test_only_emptying_frees_the_space(store: ProjectStore, trash: Trashcan) -> None:
    for _ in range(3):
        add(store)
        trash.discard("emma")
    first, *others = trash.contents().books
    left = trash.empty(first.entry)
    assert list(left.books) == others
    assert left.size == sum(book.size for book in others)
    assert trash.empty().size == 0
    assert [p.name for p in store.trash_dir.iterdir() if p.is_dir()] == []


@pytest.mark.parametrize("entry", ["..", ".", "../projects", "emma", ".trash.lock", ""])
def test_only_what_is_in_the_trash_can_be_deleted(
    store: ProjectStore, trash: Trashcan, entry: str
) -> None:
    add(store)
    with pytest.raises(NotFoundError, match="in the trash"):
        trash.empty(entry)
    with pytest.raises(NotFoundError, match="in the trash"):
        trash.restore(entry)
    assert store.open("emma").book().metadata.title == "Emma"


def test_the_one_that_is_meant_is_found_by_name_id_or_title(
    store: ProjectStore, trash: Trashcan
) -> None:
    add(store, "Emma")
    add(store, "The Watsons")
    first, second = trash.discard("emma"), trash.discard("the-watsons")
    contents = trash.contents()
    assert contents.find("the watsons") == contents.find("the-watsons") == second
    assert contents.find(first.entry) == first
    add(store, "Emma")
    again = trash.discard("emma")
    with pytest.raises(RecitaraError, match="Which one") as caught:
        trash.contents().find("emma")
    assert first.entry in str(caught.value)
    assert again.entry in str(caught.value)


# --- When something is in the way ----------------------------------------------------------


def refusing(monkeypatch: pytest.MonkeyPatch, error: OSError) -> None:
    def refuse(*_: object) -> None:
        raise error

    monkeypatch.setattr(Path, "rename", refuse)


def test_a_book_with_an_open_file_stays_whole_where_it_is(
    store: ProjectStore, trash: Trashcan, monkeypatch
) -> None:
    project = add(store)
    files = sorted(p.name for p in project.root.iterdir())
    monkeypatch.setattr("recitara.files._PATIENCE_S", 0.0)
    with monkeypatch.context() as patch:
        refusing(patch, PermissionError(errno.EACCES, "in use"))
        with pytest.raises(BusyError, match="nothing has been changed"):
            trash.discard("emma")
    assert trash.contents().books == ()
    assert set(files) <= {p.name for p in project.root.iterdir()}
    assert store.open("emma").book().metadata.title == "Emma"


def test_a_folder_moves_to_another_disk_as_a_whole(tmp_path: Path, monkeypatch) -> None:
    source, target = tmp_path / "a" / "emma", tmp_path / "b" / "emma"
    (source / "audio").mkdir(parents=True)
    (source / "audio" / "1.flac").write_bytes(b"sound")
    rename = Path.rename

    def between_disks(self: Path, other: Path) -> Path:
        if self.parent != other.parent:
            raise OSError(errno.EXDEV, "another disk")
        return rename(self, other)

    monkeypatch.setattr(Path, "rename", between_disks)
    move_folder(source, target)
    assert (target / "audio" / "1.flac").read_bytes() == b"sound"
    assert list((tmp_path / "a").iterdir()) == []
    assert list((tmp_path / "b").iterdir()) == [target]

    def full(*_: object, **__: object) -> None:
        raise OSError(errno.ENOSPC, "no space")

    monkeypatch.setattr(shutil, "copytree", full)
    with pytest.raises(OSError, match="no space"):
        move_folder(target, source)
    assert (target / "audio" / "1.flac").exists()
    assert list((tmp_path / "a").iterdir()) == []


def test_what_could_not_be_deleted_is_no_book_and_goes_next_time(
    store: ProjectStore, trash: Trashcan, monkeypatch
) -> None:
    add(store)
    trash.discard("emma")
    with monkeypatch.context() as patch:

        def stuck(folder: Path) -> None:
            raise PermissionError(errno.EACCES, "in use", str(folder / "book.json"))

        patch.setattr(shutil, "rmtree", stuck)
        with pytest.raises(BusyError, match="Not everything could be deleted: in use"):
            trash.empty()
    contents = trash.contents()
    assert contents.books == ()
    assert contents.size > 0
    assert trash.empty().size == 0


@pytest.mark.skipif(os.name == "nt", reason="needs a right that Windows seldom gives")
def test_a_book_that_lives_on_another_disk_is_deleted_there(
    store: ProjectStore, trash: Trashcan, tmp_path: Path
) -> None:
    add(store).root.rename(tmp_path / "elsewhere")
    (store.root / "emma").symlink_to(tmp_path / "elsewhere")
    gone = trash.discard("emma")
    assert gone.size > 100
    trash.empty(gone.entry)
    assert not (tmp_path / "elsewhere").exists()
    assert trash.contents().size == 0
