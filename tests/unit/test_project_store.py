"""Projects on disk: what survives crashes, strangers and other processes."""

import json
import multiprocessing
import os
import threading
import time
from pathlib import Path

import pytest

from recitara.contract.errors import BrokenProjectError, BusyError, NotFoundError
from recitara.domain.book import Book, BookMetadata, Chapter, Paragraph, SourceRef
from recitara.project.files import read_replaceable, write_atomically
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.store import ProjectStore


def book(title: str) -> Book:
    source = SourceRef(file="a.txt", line=1)
    paragraphs = (Paragraph(index=0, start=0, end=6, source=source),)
    chapter = Chapter(index=0, title="One", text="Hello.", paragraphs=paragraphs)
    return Book(metadata=BookMetadata(title=title, author="Ann"), chapters=(chapter,))


def add(store: ProjectStore, title: str = "Emma") -> Project:
    def fill(draft: Project) -> Manifest:
        draft.save_book(book(title))
        return Manifest(id=draft.id, title=title)

    return store.create(fill)


@pytest.fixture
def store(tmp_path: Path) -> ProjectStore:
    return ProjectStore(tmp_path / "projects")


def test_books_with_the_same_title_live_side_by_side(store: ProjectStore) -> None:
    assert [add(store).id for _ in range(3)] == ["emma", "emma-2", "emma-3"]
    assert {p.id for p in store.all()} == {"emma", "emma-2", "emma-3"}
    manifest = store.open("emma-2").manifest()
    assert (manifest.id, manifest.author, manifest.words) == ("emma-2", "Ann", 1)


def test_a_failed_creation_leaves_nothing_behind(store: ProjectStore) -> None:
    def fail(draft: Project) -> Manifest:
        draft.save_book(book("Emma"))
        raise RuntimeError("no space")

    with pytest.raises(RuntimeError):
        store.create(fail)
    assert store.all() == []
    assert [p.name for p in store.root.iterdir()] == []


@pytest.mark.parametrize("content", ["", "{", '{"schema_version": 1}', "[]", "\x00\xff"])
def test_a_broken_project_is_shown_and_harms_nobody(store: ProjectStore, content: str) -> None:
    add(store)
    broken = add(store, "Broken")
    (broken.root / "project.json").write_text(content, encoding="latin-1")
    listed = {p.id: p for p in store.all()}
    assert listed["emma"].manifest is not None
    assert "“broken” cannot be read: " in listed["broken"].problem


def test_a_damaged_script_names_the_file(store: ProjectStore) -> None:
    project = add(store)
    (project.root / "script").mkdir()
    (project.root / "script" / "ch-001.json").write_text('{"chapter": "x"}')
    with pytest.raises(BrokenProjectError, match=r"script/ch-001.json\): chapter: "):
        project.script(0)


@pytest.mark.parametrize(
    "bad", ["../secret", "..", "", "emma/../../secret", "/etc", "Emma", "c:\\x"]
)
def test_ids_cannot_point_outside(store: ProjectStore, bad: str) -> None:
    add(store)
    outside = store.root.parent / "secret"
    outside.mkdir()
    (outside / "project.json").write_text("{}")
    with pytest.raises(NotFoundError):
        store.open(bad)


def test_discarded_projects_can_be_brought_back(store: ProjectStore) -> None:
    add(store)
    where = store.discard("emma")
    assert store.all() == []
    where.rename(store.root / "emma")
    assert store.open("emma").book().metadata.title == "Emma"


def test_a_folder_that_lost_its_manifest_can_be_discarded(store: ProjectStore) -> None:
    project = add(store)
    (project.root / "project.json").unlink()
    assert "the file is missing" in store.all()[0].problem
    store.discard("emma")
    assert store.all() == []


def test_leftovers_of_a_crash_are_cleared_away_after_a_day(store: ProjectStore) -> None:
    add(store)
    old, fresh = store.root / ".new-old", store.root / ".new-fresh"
    old.mkdir()
    fresh.mkdir()
    os.utime(old, (1, 1))
    add(store)
    assert (old.exists(), fresh.exists()) == (False, True)


def test_a_project_in_use_is_not_discarded(store: ProjectStore) -> None:
    project = add(store)
    with project.working(), pytest.raises(BusyError, match="Another job"):
        store.discard("emma")


def test_a_renamed_folder_is_a_renamed_project(store: ProjectStore) -> None:
    add(store).root.rename(store.root / "emma-old")
    assert store.open("emma-old").manifest().id == "emma-old"


# --- Schema versions -----------------------------------------------------------------------


def _set_version(project: Project, version: object) -> None:
    file = project.root / "project.json"
    raw = json.loads(file.read_text()) | {"schema_version": version}
    file.write_text(json.dumps(raw))


def test_older_projects_are_upgraded_step_by_step(tmp_path: Path) -> None:
    def rename_field(root: Path, raw: dict) -> dict:
        assert root.name == "emma"
        return {k: v for k, v in raw.items() if k != "writer"} | {"author": raw["writer"]}

    store = ProjectStore(tmp_path / "projects", migrations={0: rename_field})
    project = add(store)
    file = project.root / "project.json"
    raw = json.loads(file.read_text())
    raw["writer"] = raw.pop("author")
    file.write_text(json.dumps(raw))
    _set_version(project, 0)
    assert project.manifest().author == "Ann"
    project.save_manifest(project.manifest())
    assert json.loads(file.read_text())["schema_version"] == 1


def test_projects_from_the_future_are_refused_politely(store: ProjectStore) -> None:
    project = add(store)
    _set_version(project, 99)
    with pytest.raises(BrokenProjectError, match=r"newer Recitara\. Please update"):
        project.manifest()


# --- Writing and locking ---------------------------------------------------------------------


def test_an_interrupted_write_keeps_the_old_file(tmp_path: Path, monkeypatch) -> None:
    file = tmp_path / "a.json"
    write_atomically(file, b"old")

    def power_cut(*_: object) -> None:
        raise OSError("power cut")

    monkeypatch.setattr(os, "fsync", power_cut)
    with pytest.raises(OSError, match="power cut"):
        write_atomically(file, b"new")
    assert file.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [file]


def test_a_file_that_somebody_is_reading_is_replaced_as_soon_as_they_are_done(
    tmp_path: Path, monkeypatch
) -> None:
    file = tmp_path / "a.json"
    write_atomically(file, b"old")
    refusals = iter([PermissionError("in use"), PermissionError("in use")])
    replace = Path.replace

    def refuse_twice(self: Path, target: Path) -> Path:
        for refusal in refusals:
            raise refusal
        return replace(self, target)

    monkeypatch.setattr("recitara.project.files._PATIENCE_S", 5.0)
    monkeypatch.setattr(Path, "replace", refuse_twice)
    write_atomically(file, b"new")
    assert file.read_bytes() == b"new"


def test_a_file_that_is_being_replaced_is_read_as_soon_as_the_new_one_is_there(
    tmp_path: Path, monkeypatch
) -> None:
    file = tmp_path / "a.json"
    write_atomically(file, b"new")
    refusals = iter([PermissionError("in use"), PermissionError("in use")])
    read = Path.read_bytes

    def refuse_twice(self: Path) -> bytes:
        for refusal in refusals:
            raise refusal
        return read(self)

    monkeypatch.setattr("recitara.project.files._PATIENCE_S", 5.0)
    monkeypatch.setattr(Path, "read_bytes", refuse_twice)
    assert read_replaceable(file) == b"new"


def test_edits_from_many_threads_all_arrive(store: ProjectStore) -> None:
    project = add(store)

    def note(number: int) -> None:
        with project.changing() as changes:
            seen = changes.manifest.pronunciations
            changes.set(pronunciations={**seen, str(number): "x"})

    threads = [threading.Thread(target=note, args=(n,)) for n in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(project.manifest().pronunciations) == 12


def _count_up(root: Path, times: int) -> None:
    project = Project(root)
    for _ in range(times):
        with project.changing() as changes:
            count = changes.manifest.recasts.get("n", 0)
            changes.set(recasts={"n": count + 1})


def test_edits_from_two_processes_all_arrive(store: ProjectStore) -> None:
    project = add(store)
    context = multiprocessing.get_context("spawn")
    other = context.Process(target=_count_up, args=(project.root, 15))
    other.start()
    _count_up(project.root, 15)
    other.join(30)
    assert project.manifest().recasts["n"] == 30


def _work_for_a_while(root: Path, started, stop) -> None:
    with Project(root).working():
        started.set()
        stop.wait(30)


def test_two_processes_do_not_work_on_one_book(store: ProjectStore) -> None:
    project = add(store)
    context = multiprocessing.get_context("spawn")
    started, stop = context.Event(), context.Event()
    other = context.Process(target=_work_for_a_while, args=(project.root, started, stop))
    other.start()
    assert started.wait(30)
    before = time.monotonic()
    with (
        pytest.raises(BusyError, match="Another job is already working on “emma”"),
        project.working(),
    ):
        pass
    assert time.monotonic() - before < 1
    with project.changing() as changes:  # Editing goes on meanwhile.
        changes.set(excluded=())
    stop.set()
    other.join(30)
    with project.working():
        pass
