"""Removing a book, thinking again, and making room: in the terminal and through the service."""

import json
import re
from pathlib import Path

import pytest
from terminal import Run, complaint, ok

from recitara.client import Client
from recitara.contract.errors import NotFoundError
from recitara.files import DELETING


@pytest.fixture
def house(run: Run, book_file: Path) -> str:
    ok(run("new", book_file))
    return "the-house"


def listed(run: Run) -> list[str]:
    return [p["id"] for p in json.loads(ok(run("projects", "--json")))]


def test_a_removed_book_says_where_it_is_and_what_it_still_takes(run: Run, house: str) -> None:
    result = run("remove", house)
    assert re.search(r"“The House” is in the trash now: \S+[/\\]trash[/\\]the-house-", ok(result))
    assert re.search(r"It still takes \d+ kB", result.stderr)
    assert "recitara trash restore the-house" in result.stderr
    assert listed(run) == []
    shown = ok(run("trash"))
    assert re.search(r"the-house +The House +\d+ \w+ \d{4} \d\d:\d\d +\d+ kB", shown)
    assert run("remove", house).stderr == "Error: There is no project “the-house”.\n"


def test_a_book_comes_back_by_name_even_if_the_name_is_taken(
    run: Run, house: str, book_file: Path
) -> None:
    ok(run("remove", house))
    assert ok(run("trash", "restore", "the house")) == "“The House” is back.\n"
    assert listed(run) == [house]
    ok(run("remove", house))
    ok(run("new", book_file))
    assert "It is called the-house-2 now." in ok(run("trash", "restore", house))
    assert "There is no book “emma” in the trash." in run("trash", "restore", "emma").stderr


def test_the_same_book_twice_is_told_apart(run: Run, house: str, book_file: Path) -> None:
    ok(run("remove", house))
    ok(run("new", book_file))
    ok(run("remove", house))
    names = [b["entry"] for b in json.loads(ok(run("trash", "--json")))["books"]]
    shown = ok(run("trash"))
    assert all(name in shown for name in names)
    unclear = run("trash", "restore", house)
    assert unclear.exit_code == 1
    assert "Which one? the-house-" in unclear.stderr
    ok(run("trash", "empty", names[0], "--yes"))
    ok(run("trash", "restore", house))


def test_nothing_is_deleted_without_a_yes(run: Run, house: str, monkeypatch) -> None:
    ok(run("remove", house))
    assert "so say --yes" in complaint(run("trash", "empty"))
    monkeypatch.setattr("recitara.cli.trash._somebody_is_there", lambda: True)
    no = run("trash", "empty", stdin="n\n")
    assert "Delete 1 book for good and free" in no.stdout
    assert "Nothing was deleted." in ok(no)
    assert "the-house" in ok(run("trash"))
    assert "Deleted “The House”." in ok(run("trash", "empty", house, stdin="y\n"))
    assert ok(run("trash")) == ok(run("trash", "empty")) == "The trash is empty.\n"


def test_what_an_interrupted_deletion_left_goes_as_well(run: Run, tmp_path: Path) -> None:
    half = tmp_path / "home" / "trash" / f"{DELETING}emma"
    half.mkdir(parents=True)
    (half / "chapter.flac").write_bytes(bytes(5000))
    assert ok(run("trash", "empty", "--yes")) == (
        "Deleted what is left over there. 5 kB are free again.\n"
    )


def test_a_client_can_do_all_of_it(make_service, book_file: Path) -> None:
    client: Client = make_service().client
    book = client.create_project([book_file]).project.id
    gone = client.discard_project(book)
    assert (gone.project, gone.title) == (book, "The House")
    trash = client.trash()
    assert trash.books == (gone,)
    assert trash.size == gone.size > 0
    assert client.restore_project(gone.entry).id == book
    again = client.discard_project(book)
    assert client.empty_trash(again.entry).books == ()
    assert client.empty_trash().size == 0
    with pytest.raises(NotFoundError, match="in the trash"):
        client.restore_project(again.entry)
