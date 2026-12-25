"""What the window says about the trash."""

from datetime import UTC, datetime

from recitara.contract.trash import Trash, TrashedBook
from recitara.contract.wording.format import moment
from recitara.desktop.model import trash as says

THEN = datetime(2026, 2, 3, 16, 5, tzinfo=UTC)


def book(entry: str, size: int) -> TrashedBook:
    return TrashedBook(
        entry=entry, project="emma", title="Emma", discarded_at=THEN, size=size, path=f"/t/{entry}"
    )


TRASH = Trash(folder="/t", size=2_500_000, books=(book("a", 1_500_000), book("b", 1_000_000)))


def test_a_book_that_leaves_takes_its_size_with_it():
    left = says.without(TRASH, "a")
    assert [b.entry for b in left.books] == ["b"]
    assert left.size == 1_000_000
    assert says.without(TRASH, "c") == TRASH


def test_the_way_to_the_trash_is_there_only_while_it_holds_something():
    assert says.label(TRASH) == "Trash, 2 books"
    assert says.label(says.emptied(TRASH)) == ""
    assert says.label(None) == ""


def test_what_could_not_be_deleted_can_be_tried_again():
    remains = says.without(says.without(TRASH, "a"), "b").model_copy(update={"size": 70_000})
    assert says.label(remains) == "Trash"
    assert "70 kB of files that could not be deleted before" in says.about(remains)
    assert says.before_emptying(remains).startswith("What is left in the trash is deleted")


def test_the_question_before_says_where_a_book_goes_and_that_no_space_is_free_yet():
    question = says.before_trashing("Emma", TRASH)
    assert "Recitara’s own trash, the folder /t." in question
    assert "free only once you empty the trash" in question


def test_times_are_those_of_the_clock_on_the_wall():
    here = THEN.astimezone()
    assert moment(THEN) == f"{here.day} Feb 2026, {here:%H:%M}"
