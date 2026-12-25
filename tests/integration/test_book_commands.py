"""A book and its chapters, corrected on the command line."""

import json
import re
from pathlib import Path

import pytest
from terminal import Run, complaint, ok

from recitara.domain.book import Omission, OmissionReason, SourceRef

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8


@pytest.fixture
def house(run: Run, book_file: Path) -> str:
    """A book that is recorded and exported."""
    assert run("make", book_file).exit_code == 3
    return "the-house"


# --- The book ----------------------------------------------------------------------------


def test_a_book_shows_its_details_with_and_without_show(run: Run, house: str) -> None:
    shown = ok(run("book", house))
    rows = {line.split()[0]: line.split()[1:] for line in shown.splitlines()}
    assert rows["Title"] == ["The", "House"]
    assert rows["Author"] == ["A.", "Nonymous"]
    assert rows["Language"] == ["English"]
    assert rows["State"] == ["Finished."]
    assert "Translator" not in rows
    assert ok(run("book", "show", house)) == shown
    detail = json.loads(ok(run("book", house, "--json")))
    assert (detail["id"], detail["chapters"]) == (house, 3)
    assert run("book", "ghost").stderr == "Error: There is no project “ghost”.\n"


def test_details_and_cover_are_corrected(run: Run, house: str, tmp_path: Path) -> None:
    cover = tmp_path / "cover.png"
    cover.write_bytes(PNG)
    changes = ("--author", "Ann", "--series", "Houses", "--number", "2", "--cover", cover)
    said = ok(run("book", "edit", house, *changes))
    assert "The finished files have to be written again. Next: recitara export the-house" in said
    shown = ok(run("book", house))
    assert re.search(r"Series +Houses, 2", shown)
    assert "cover.png" in shown
    known = json.loads(ok(run("book", "edit", house, "--series", "", "--json")))["metadata"]
    assert (known["title"], known["author"], known["series"]) == ("The House", "Ann", "")


def test_a_book_keeps_a_title_and_takes_only_pictures(run: Run, house: str, book_file) -> None:
    assert "A book needs a title." in complaint(run("book", "edit", house, "--title", " "))
    assert "Say what to change" in complaint(run("book", "edit", house))
    assert "has to be a JPEG or PNG" in run("book", "edit", house, "--cover", book_file).stderr
    assert "There is no file" in run("book", "edit", house, "--cover", "no.png").stderr


# --- Its chapters -------------------------------------------------------------------------


def test_a_chapter_is_renamed_for_the_player(run: Run, house: str) -> None:
    assert "2  The Window" in ok(run("chapters", house))
    said = ok(run("chapters", "rename", house, "2", "A Window"))
    assert said.startswith("Chapter 2 is called “A Window” now.\nThe finished files have to be")
    assert "2  A Window" in ok(run("chapters", "show", house))
    assert "02 - A Window.mp3" in ok(run("export", house))
    assert "There is no chapter 9." in run("chapters", "rename", house, "9", "X").stderr


def test_chapters_are_left_out_and_put_back(run: Run, house: str) -> None:
    said = ok(run("chapters", "leave-out", house, "1,3"))
    assert said.startswith("Chapters 1,3 are left out of the audiobook now.\n")
    assert "have to be written again" in said, "the files still have all chapters"
    listed = json.loads(ok(run("chapters", house, "--json")))
    assert [chapter["excluded"] for chapter in listed] == [True, False, True]
    assert ok(run("export", house)).count(".mp3") == 1
    back = ok(run("chapters", "put-back", house, "3"))
    assert "Chapter 3 is in the audiobook again." in back
    assert "Next: recitara export the-house" in back
    assert "1  The Door" in ok(run("chapters", house))


def test_not_everything_can_be_left_out(run: Run, house: str) -> None:
    refused = run("chapters", "leave-out", house, "1-3")
    assert (refused.exit_code, refused.stderr) == (
        1,
        "Error: At least one chapter has to stay in.\n",
    )
    assert run("chapters", "leave-out", house, "3-4").exit_code == 1
    assert "left out" not in ok(run("chapters", house))


def test_a_part_that_was_exported_on_purpose_is_not_out_of_date(run: Run, house: str) -> None:
    run("export", house, "--chapters", "1-2")
    assert "The finished files do not have 1 chapter yet." in ok(run("book", house))
    ok(run("chapters", "leave-out", house, "3"))
    assert "Finished." in ok(run("book", house))
    ok(run("chapters", "leave-out", house, "2"))
    assert "Something changed since the last export." in ok(run("book", house))


# --- What is not read ---------------------------------------------------------------------


def omission(number: int, reason: OmissionReason) -> Omission:
    source = SourceRef(file="The_House.txt", line=number)
    return Omission(source=source, text=f"Passage {number}", reason=reason)


def test_what_is_not_read_is_listed_with_the_reason(make_run, book_file: Path) -> None:
    from studio_fakes import load_book

    left_out = (
        *(omission(n, OmissionReason.PAGE_NUMBER) for n in range(1, 8)),
        omission(9, OmissionReason.FOOTNOTE),
    )
    run = make_run(
        load_book=lambda *a, **k: load_book(*a, **k).model_copy(update={"omissions": left_out})
    )
    assert "see: recitara chapters unread the-house" in run("new", book_file).stderr
    shown = ok(run("chapters", "unread", "the-house"))
    assert "Page numbers (page_number)  7 passages" in shown
    assert "Notes would interrupt the story." in shown
    assert "The_House.txt:5  Passage 5" in shown
    assert "Passage 6" not in shown
    assert "… and 2 more: --all shows them." in shown
    assert "Passage 7" in ok(run("chapters", "unread", "the-house", "--all"))
    only = ok(run("chapters", "unread", "the-house", "--reason", "footnote", "--json"))
    assert [o["text"] for o in json.loads(only)] == ["Passage 9"]
    assert "8 passages not read" in run("chapters", "the-house").stderr


def test_footnotes_and_captions_are_read_if_somebody_asks(make_run, book_file: Path) -> None:
    from studio_fakes import load_book

    asked = []

    def reader(paths, *, options=None, progress=None):
        asked.append((options.read_footnotes, options.read_captions))
        return load_book(paths, options=options)

    run = make_run(load_book=reader)
    ok(run("new", book_file))
    ok(run("new", book_file, "--footnotes", "--title", "Second"))
    run("make", book_file, "--footnotes", "--captions")
    assert asked == [(False, False), (True, False), (True, True)]
    again = run("make", "second", "--captions")
    assert "are decided when a book is added" in again.stderr
    assert len(asked) == 3
