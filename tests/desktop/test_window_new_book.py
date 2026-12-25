"""Books come in: chosen, dropped, or fetched from Project Gutenberg."""

from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from sampled import SampledWindow, wait_until

from recitara.contract.projects import NewProject
from recitara.desktop.bridge import incoming
from recitara.ports import RecitaraError

# The newer way to make one is not there in all versions we support.
pytestmark = pytest.mark.filterwarnings("ignore:.*QDrag(Enter|Move)Event:DeprecationWarning")

LETTER = "Letter {n}\n\nMy dear, it rains.\n\nLetter of the law\n\nYours.\n"


@pytest.fixture
def letters(tmp_path: Path) -> Path:
    """A folder with a file for each chapter, and other things."""
    folder = tmp_path / "Letters"
    (folder / ".hidden").mkdir(parents=True)
    for number in (1, 2, 10):
        (folder / f"Letter {number}.txt").write_text(LETTER.format(n=number), encoding="utf-8")
    (folder / ".hidden" / "Letter 3.txt").write_text("No.", encoding="utf-8")
    (folder / "notes.xls").write_bytes(b"x")
    return folder


def drop(sample: SampledWindow, *paths: Path) -> None:
    """Drop files in the middle of the window, as a file manager does."""
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    middle = QPointF(sample.window.width() / 2, sample.window.height() / 2)
    held = (Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton)
    no_key = Qt.KeyboardModifier.NoModifier
    QCoreApplication.sendEvent(sample.window, QDragEnterEvent(middle.toPoint(), *held, no_key))
    sample.settle()
    QCoreApplication.sendEvent(sample.window, QDropEvent(middle, *held, no_key))
    sample.settle()


def test_a_folder_dropped_on_the_shelf_becomes_a_book(window, letters: Path) -> None:
    drop(window, letters)
    assert window.hub.navigation.place.page == "new"
    wait_until(lambda: "Letters/Letter 10.txt" in window.words(), "the files")
    names = [row["name"] for row in window.recitara.bridge.newBook.files.rows]
    assert names == [f"Letters/Letter {n}.txt" for n in (1, 2, 10)]
    assert "1 other file cannot be read as a book: Letters/notes.xls." in window.words()

    window.click(window.item("TextField", label="Title"))
    window.type("Rain")
    window.click(window.item("Button", text="Add to the library"))
    wait_until(lambda: window.hub.navigation.place.page == "book", "the new book")
    assert window.hub.navigation.place.section == "text"
    made = window.served.client.project(window.hub.navigation.place.book)
    assert (made.metadata.title, made.chapters) == ("Rain", 3)
    assert not window.recitara.bridge.newBook.chosen


def test_what_is_dropped_is_copied_even_if_the_file_manager_would_rather_move_it(
    window, letters: Path
) -> None:
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(letters / "Letter 1.txt"))])
    middle = QPointF(window.window.width() / 2, window.window.height() / 2)
    actions = Qt.DropAction.CopyAction | Qt.DropAction.MoveAction
    held = (actions, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    events = [
        QDragEnterEvent(middle.toPoint(), *held),
        QDragMoveEvent(middle.toPoint(), *held),
        QDropEvent(middle, *held),
    ]
    for event in events:
        event.setDropAction(Qt.DropAction.MoveAction)
        QCoreApplication.sendEvent(window.window, event)
        window.settle()
        assert event.isAccepted()
    # Qt does not pass on what is answered to the first one.
    assert [e.dropAction() for e in events[1:]] == [Qt.DropAction.CopyAction] * 2


def test_a_chapter_pattern_shows_what_it_finds_while_it_is_typed(window, letters: Path) -> None:
    window.show("new")
    drop(window, letters)
    window.click(window.item("Words", text="Chapters, footnotes and captions"))
    window.click(window.item("TextField", label="Chapters begin with"))
    window.type("(Letter")
    wait_until(lambda: "This pattern is not complete yet" in window.words(), "the mistake")
    window.type(")")
    wait_until(lambda: "Finds 2 chapters in this file" in window.words(), "the chapters")
    assert "line 5" in window.words()
    window.type(" \\d")
    wait_until(lambda: "Finds 1 chapter in this file" in window.words(), "the only one")


def test_other_files_begin_with_other_choices(window, letters: Path, tmp_path: Path) -> None:
    drop(window, letters)
    window.click(window.item("TextField", label="Title"))
    window.type("Rain")
    (tmp_path / "snow.txt").write_text("It snows.", encoding="utf-8")
    drop(window, tmp_path / "snow.txt")
    wait_until(lambda: "snow.txt" in window.words(), "the other file")
    assert window.item("TextField", label="Title").property("text") == ""
    assert "Letters/" not in window.words()


def test_a_search_is_still_there_after_a_look_at_another_page(window) -> None:
    window.show("new")
    window.click(window.item("SearchField", label="Title or author"))
    window.type("austen")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: "Emma" in window.words(), "the books")
    window.show("settings")
    window.show("new")
    assert window.item("SearchField", label="Title or author").property("text") == "austen"
    assert "Emma" in window.words()


def test_the_same_files_lead_to_the_same_book_unless_somebody_insists(window, letters) -> None:
    library = window.recitara.bridge.library_bridge
    books = library.count

    def add() -> str:
        window.show("new")
        drop(window, letters)
        window.click(window.item("Button", text="Add to the library"))
        wait_until(lambda: window.hub.navigation.place.page == "book", "the book")
        return window.hub.navigation.place.book

    assert add() == add()
    assert "is in your library already" in window.words()
    window.click(window.item("Link", text="Add it once more"))
    wait_until(lambda: "is in your library now" in window.words(), "the second one")
    wait_until(lambda: library.count == books + 2, "both on the shelf")
    first = window.hub.navigation.place.book
    window.click(window.item("Link", text="Open it"))
    assert window.hub.navigation.place.book != first


def test_what_is_no_book_is_refused_with_the_reason(window, tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "photo.jpg").write_bytes(b"x")
    drop(window, tmp_path / "photo.jpg")
    assert "There is no book in there. Recitara reads .epub, .txt" in window.words()
    for number in range(4):
        (tmp_path / f"{number}.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(incoming, "_MOST", 3)
    drop(window, tmp_path)
    assert "Choose the folder of one book." in window.words()


def test_a_book_the_service_cannot_read_stays_chosen(window, tmp_path: Path) -> None:
    (tmp_path / "empty.epub").write_bytes(b"not an EPUB")
    window.show("new")
    drop(window, tmp_path / "empty.epub")
    window.click(window.item("Button", text="Add to the library"))
    wait_until(lambda: "This book could not be added" in window.words(), "the reason")
    assert "empty.epub" in window.words()
    window.click(window.item("Button", text="Choose something else"))
    assert "Drop a book here" in window.words()


def test_old_files_in_other_encodings_can_be_looked_into(tmp_path: Path) -> None:
    (tmp_path / "old.txt").write_bytes("Caf\xe9 \x93Procope\x94".encode("latin-1"))
    assert incoming.look_into([tmp_path / "old.txt"]).text == "Café “Procope”"


def test_a_book_is_found_and_fetched_from_project_gutenberg(window, monkeypatch) -> None:
    client, asked = "recitara.client.Client", []
    ghost = window.served.client.project("the-canterville-ghost")

    def fetch(_, number, options=None, *, reuse=False):
        asked.append((number, reuse))
        if len(asked) == 1:
            raise RecitaraError("Project Gutenberg does not answer.")
        return NewProject(project=ghost, known=False)

    monkeypatch.setattr(f"{client}.create_project_from_gutenberg", fetch)
    window.show("new")
    window.click(window.item("SearchField", label="Title or author"))
    window.type("austen")
    window.click(window.item("Button", text="Search"))
    wait_until(lambda: "Pride and Prejudice" in window.words(), "the books")
    window.click(window.items("Button", text="Add")[1])
    wait_until(lambda: "Project Gutenberg does not answer." in window.words(), "the reason")
    window.click(window.items("Button", text="Add")[1])
    wait_until(lambda: window.hub.navigation.place.book == ghost.id, "the book")
    assert asked == [(1342, True), (1342, True)]


def test_a_search_says_when_there_is_nothing_and_when_it_failed(window, monkeypatch) -> None:
    def search(_, words: str):
        if words == "broken":
            raise RecitaraError("There is no internet.")
        return []

    monkeypatch.setattr("recitara.client.Client.search_gutenberg", search)
    window.show("new")
    window.click(window.item("SearchField", label="Title or author"))
    window.type("nothing")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: "Nothing found for “nothing”. Try fewer words." in window.words())
    window.press(Qt.Key.Key_Escape)
    assert "Nothing found" not in window.words()
    window.type("broken")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: "There is no internet." in window.words(), "the reason")
