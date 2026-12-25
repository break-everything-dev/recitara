"""The shelf, against the real service."""

from PySide6.QtCore import Qt
from sampled import SampledWindow, wait_until

from recitara.contract.projects import ProjectSummary
from recitara.contract.requests import ProjectPatch
from recitara.ports import RecitaraError


def titles(sample: SampledWindow) -> list[str]:
    return [row["title"] for row in sample.recitara.bridge.library_bridge.others.rows]


def test_the_shelf_shows_the_book_touched_last_and_all_the_others(window) -> None:
    said = window.words()
    assert "2 of 7 chapters recorded" in said
    assert "Record the rest" in said
    assert titles(window)[:2] == ["Middlemarch", "The Adventures of Sherlock Holmes"]
    assert len(titles(window)) == 6


def test_the_button_leads_to_what_comes_next(window) -> None:
    window.click(window.item("Button", text="Record the rest"))
    place = window.hub.navigation.place
    assert (place.page, place.book, place.section) == ("book", "the-canterville-ghost", "make")


def test_a_book_opens_with_the_keyboard_too(window) -> None:
    middlemarch = window.items("ShelfBook")[0]
    middlemarch.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    window.press(Qt.Key.Key_Space)
    assert window.hub.navigation.place.book == "middlemarch"


def test_an_empty_shelf_says_how_to_begin(open_window) -> None:
    empty = open_window("empty")
    empty.show("library")
    assert "Which book would you like to hear?" in empty.words()
    empty.click(empty.item("Button", text="New audiobook", size="large"))
    assert empty.hub.navigation.place.page == "new"


def test_a_book_that_cannot_be_read_says_why_and_stays_closed(open_window) -> None:
    sample = open_window("damaged")
    sample.show("library")
    (broken,) = (item for item in sample.items("ShelfBook") if item.property("damaged"))
    assert "cannot be read" in broken.property("problem")
    sample.click(broken)
    assert sample.hub.navigation.place.page == "library"


def test_a_book_goes_to_the_trash_after_a_question(window) -> None:
    window.click(window.items("IconButton", symbol="ellipsis")[1])
    window.click(window.item("MenuItem", text="Move to the trash…"))
    assert "“Middlemarch”, its cast" in window.words()
    assert f"the folder {window.home / 'trash'}" in window.words()
    window.click(window.item("Button", text="Move to the trash"))
    assert "Middlemarch" not in titles(window)
    wait_until(lambda: "“Middlemarch” is in the trash." in window.words(), "the notice")
    assert "middlemarch" not in [p.id for p in window.served.client.projects()]


def trashed(sample: SampledWindow, title: str) -> int:
    """Return which row of the trash is about a book."""
    rows = sample.recitara.bridge.library_bridge.trashcan.books.rows
    return next(n for n, row in enumerate(rows) if row["title"] == title)


def test_a_removed_book_can_be_taken_back_at_once(window) -> None:
    window.recitara.bridge.library_bridge.trash("middlemarch")
    window.click(window.item("Link", text="Take it back"))
    wait_until(lambda: "“Middlemarch” is back on the shelf." in window.words(), "the notice")
    wait_until(lambda: "Middlemarch" in titles(window), "the book")
    assert not window.served.client.trash().books


def test_the_trash_shows_what_it_holds_and_gives_it_back(window) -> None:
    client = window.served.client
    assert not window.items("Button", symbol="trash")
    client.discard_project("frankenstein-or-the-modern-prometheus")
    client.discard_project("middlemarch")
    window.click(window.item("Button", text="Trash, 2 books"))
    assert "Mary Wollstonecraft Shelley" in window.words()
    assert "2 books" in window.recitara.bridge.library_bridge.trashcan.about
    window.click(window.items("Button", text="Put it back")[trashed(window, "Middlemarch")])
    wait_until(lambda: "Middlemarch" in titles(window), "the book")
    assert window.item("Button", text="Trash, 1 book")


def test_the_trash_is_emptied_only_after_a_question(window) -> None:
    client = window.served.client
    client.discard_project("the-yellow-wallpaper")
    client.discard_project("middlemarch")
    window.click(window.item("Button", text="Trash, 2 books"))
    window.click(window.items("Button", text="Delete…")[trashed(window, "Middlemarch")])
    assert "“Middlemarch” in the trash are deleted" in window.words()
    window.click(window.item("Button", text="Delete it for good"))
    wait_until(lambda: len(client.trash().books) == 1, "its end")
    window.click(window.item("Button", text="Empty the trash…"))
    window.click(window.item("Button", text="Empty the trash"))
    wait_until(lambda: not client.trash().books, "the end of everything")
    wait_until(lambda: "The trash is empty." in window.words(), "the news of it")
    window.click(window.item("Button", text="Close"))
    assert not window.items("Button", symbol="trash")


def test_an_empty_shelf_still_leads_to_the_trash(window) -> None:
    for book in window.served.client.projects():
        window.served.client.discard_project(book.id)
    wait_until(lambda: "Which book would you like to hear?" in window.words(), "the empty shelf")
    window.click(window.item("Button", text="Trash, 7 books"))
    assert len(window.items("Button", text="Put it back")) == 7


def test_a_book_that_cannot_be_moved_comes_back_with_the_reason(window, monkeypatch) -> None:
    def refuse(*_) -> None:
        raise RecitaraError("A recording of this book is running.")

    monkeypatch.setattr("recitara.client.Client.discard_project", refuse)
    library = window.recitara.bridge.library_bridge
    library.trash("middlemarch")
    assert "Middlemarch" not in titles(window)
    wait_until(lambda: "Middlemarch" in titles(window), "the book")
    wait_until(lambda: "A recording of this book is running." in window.words(), "the reason")


def test_what_somebody_else_does_shows_by_itself(window) -> None:
    metadata = window.served.client.project("middlemarch").metadata
    renamed = metadata.model_copy(update={"title": "A Study of Provincial Life"})
    window.served.client.update_project("middlemarch", ProjectPatch(metadata=renamed))
    wait_until(lambda: "A Study of Provincial Life" in window.words(), "the new title")


def test_a_search_appears_among_many_books_and_looks_at_authors(window, monkeypatch) -> None:
    many = [ProjectSummary(id=f"b{n}", title=f"Book {n}", author="Ann") for n in range(12)]
    known = window.served.client.projects()
    monkeypatch.setattr("recitara.client.Client.projects", lambda _: [*known, *many])
    assert not window.items("SearchField")
    window.recitara.bridge.library_bridge.reload()
    field = window.item("SearchField")
    window.click(field)
    window.type("oscar")
    assert titles(window) == ["The Canterville Ghost"]
    window.type("x")
    assert "No title or author has these words" in window.words()
    window.press(Qt.Key.Key_Escape)
    assert len(titles(window)) == 18


def test_work_shows_on_the_shelf_and_on_the_spine_and_can_be_stopped(open_window) -> None:
    sample = open_window("recording")
    sample.show("library")
    assert "Recording" in sample.words()
    sample.click(sample.item("Button", text="Show the progress"))
    assert sample.hub.navigation.place.section == "make"
    spine = sample.item("WorkInHand")
    assert "%" in spine.property("timeLeft")
    sample.click(sample.item("IconButton", label="Stop"))
    wait_until(lambda: not sample.hub.jobs.active, "the end of the work")
    sample.settle()
    assert not sample.items("WorkInHand")
