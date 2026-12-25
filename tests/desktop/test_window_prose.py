"""A chapter as a page of a book: where its letters stand, and what mouse and keyboard do there."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QAccessible, QGuiApplication
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtTest import QTest
from sampled import wait_until
from window_builders import canterville_cast, canterville_chapters, canterville_scripts

from recitara.contract.editing.lines import TextRange
from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.prose import Pictures, ProseText
from recitara.desktop.engine import load, make_engine
from recitara.desktop.model.voice_colour import assign_colours
from recitara.desktop.preferences import PreferenceStore
from recitara.desktop.press.layout import SetChapter

COLUMN = 560
PAGE = """
import QtQuick
import Recitara.Bridge
import Recitara.Ui

Window {
    id: window

    required property ProseText text
    property var heard: []

    width: 700
    height: 600
    visible: true
    color: Theme.page

    Scroll {
        id: scroll

        objectName: "scroll"
        anchors.fill: parent

        Prose {
            objectName: "prose"
            x: 20
            y: 40
            width: 560
            text: window.text
            viewTop: scroll.contentY - y
            viewHeight: scroll.height
            onPressed: (line, offset) => window.heard.push(["pressed", line, offset])
            onReached: line => {
                text.mark(line);
                window.heard.push(["reached", line]);
            }
            onActed: line => window.heard.push(["acted", line])
            onNudged: by => scroll.contentY += by
        }
    }
}
"""


class Opened:
    """A window with nothing but a chapter, and a hand to steer it."""

    def __init__(self, folder: Path) -> None:
        self.preferences = PreferenceStore(folder / "window.json")
        self.appearance = Appearance(self.preferences)
        self.chapter, self.script = canterville_chapters()[0], canterville_scripts()[0]
        self.text = ProseText(self.appearance)
        self.show(self.script)
        self.engine = make_engine()
        file = folder / "Page.qml"
        file.write_text(PAGE, "utf-8")
        made = load(self.engine, file, {"text": self.text})
        assert isinstance(made, QQuickWindow)
        self.window = made
        QTest.qWaitForWindowExposed(made)

    def show(self, script) -> None:
        colours = assign_colours(canterville_cast().characters)
        self.text.show(self.chapter, script, colours, lambda segment: segment.speaker)

    def heard(self) -> list:
        return self.window.property("heard").toVariant()

    def item(self, name: str) -> QQuickItem:
        found = self.window.findChild(QQuickItem, name)
        assert found is not None
        return found

    def at(self, words: str, letter: int = 1) -> QPoint:
        """Where a letter of some words of the file is in the window."""
        start = self.chapter.text.index(words) + letter
        piece = next(self.text.page.stretches(start, start + 1))
        # Its left half: a stretch that is marked begins or ends at the nearer side of a letter.
        place = QPointF(piece.left + 1, piece.baseline - 4)
        return self.item("prose").mapToScene(place).toPoint()

    def pictures(self) -> dict[int, str]:
        return {row["strip"]: row["picture"] for row in self.text.strips.rows}

    def close(self) -> None:
        self.window.deleteLater()
        self.text.deleteLater()


@pytest.fixture
def opened(app, tmp_path, qt_messages):
    page = Opened(tmp_path)
    yield page
    page.close()
    assert not qt_messages


# ---- where the letters stand ----


def test_every_line_of_every_chapter_is_found_again_where_it_stands(app):
    for chapter, script in zip(canterville_chapters(), canterville_scripts(), strict=True):
        page = SetChapter(chapter, COLUMN)
        for segment in script.segments:
            first = next(page.stretches(segment.start, segment.end))
            assert page.words_at(first.left + 1, first.baseline - 3) == segment.start


def test_beside_the_words_there_is_no_line_but_a_nearest_place(app):
    page = SetChapter(canterville_chapters()[0], COLUMN)
    last = page.paragraphs[1]
    assert page.words_at(COLUMN - 1, last.bottom - 5) is None
    assert page.offset_at(COLUMN - 1, last.bottom - 5) == last.paragraph.end


def test_paragraphs_never_overlap_and_the_page_ends_with_the_last(app):
    page = SetChapter(canterville_chapters()[0], COLUMN)
    for above, below in zip(page.paragraphs, page.paragraphs[1:], strict=False):
        assert above.bottom <= below.top
    assert page.height == page.paragraphs[-1].bottom


def test_nothing_is_wider_than_the_column(app):
    for width in (300, COLUMN):
        for chapter in canterville_chapters():
            page = SetChapter(chapter, width)
            for piece in page.stretches(0, len(chapter.text)):
                assert piece.right <= width + 1


def test_larger_letters_make_a_longer_page_on_which_everything_is_found(app):
    chapter, script = canterville_chapters()[0], canterville_scripts()[0]
    usual, large = SetChapter(chapter, COLUMN), SetChapter(chapter, COLUMN, 1.3)
    assert large.height > 1.5 * usual.height
    for segment in script.segments:
        first = next(large.stretches(segment.start, segment.end))
        assert large.words_at(first.left + 1, first.baseline - 3) == segment.start


def test_the_page_follows_the_size_of_letters_at_once(opened):
    before = opened.text.height
    opened.preferences.change(text_scale=1.3)
    assert opened.text.height > 1.5 * before


# ---- what is painted ----


def test_only_what_is_in_view_is_painted(opened):
    assert opened.text.height > 5000
    assert len(opened.pictures()) < 6
    opened.item("scroll").setProperty("contentY", 4000)
    assert min(opened.pictures()) > 10


def test_words_light_up_without_setting_the_page_anew(opened):
    page, before = opened.text.page, opened.pictures()
    start = opened.chapter.text.index("Mr. Hiram")
    opened.text.hear(TextRange(start, start + 9))
    after = opened.pictures()
    assert opened.text.page is page
    assert len([strip for strip in after if after[strip] != before[strip]]) == 1


def test_a_column_of_another_width_moves_the_lines(opened):
    before = opened.text.placeOf(2000)
    opened.item("prose").setWidth(400)
    after = opened.text.placeOf(2000)
    assert after.y() > before.y()
    assert after.height() == before.height() > 20


def test_the_words_in_view_stay_in_view_when_the_column_changes(opened):
    scroll = opened.item("scroll")
    scroll.setProperty("contentY", 4040)
    offset = opened.text.page.offset_at(0, 4000)
    opened.item("prose").setWidth(400)
    wait_until(lambda: scroll.property("contentY") != 4040, "the page to follow")
    top = scroll.property("contentY") - 40
    assert abs(opened.text.placeOf(offset).y() - top) <= 33


def test_every_dot_of_a_picture_is_one_of_the_screen(opened):
    for ratio in (1.0, 1.1, 1.25, 1.5, 1.75, 2.0):
        opened.text.fit(COLUMN, ratio)
        for row in opened.text.strips.rows:
            picture = opened.text.picture(row["strip"])
            shown = opened.text.pictureWidth * ratio, row["tall"] * ratio
            assert (picture.width(), picture.height()) == pytest.approx(shown)


def test_a_page_that_is_gone_has_no_pictures(app):
    size = QGuiApplication.primaryScreen().size()
    assert Pictures().requestImage("0/0/0.0", size, size).isNull()


# ---- mouse and keyboard ----


def test_a_press_tells_the_line_and_the_place_in_the_file(opened):
    QTest.mouseClick(opened.window, Qt.MouseButton.LeftButton, pos=opened.at("grandaunt", 5))
    kind, line, offset = opened.heard()[-1]
    assert kind == "pressed"
    assert opened.chapter.text[offset:].startswith("aunt, the Dowager")
    assert opened.text.lineOf(offset) == line


def test_the_arrows_go_from_line_to_line_and_enter_acts(opened):
    lines = [segment.id for segment in opened.script.segments]
    opened.item("prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    for key in (Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Up):
        QTest.keyClick(opened.window, key)
    QTest.keyClick(opened.window, Qt.Key.Key_Return)
    went = [["reached", line] for line in (*lines[:3], lines[1])]
    assert opened.heard() == [*went, ["acted", lines[1]]]


def test_the_current_line_keeps_the_keyboard_when_it_is_scrolled_away(opened):
    opened.item("prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(opened.window, Qt.Key.Key_Down)
    opened.item("scroll").setProperty("contentY", 5000)
    QTest.keyClick(opened.window, Qt.Key.Key_Down)
    assert opened.heard()[-1] == ["reached", opened.script.segments[1].id]


def test_the_arrows_begin_with_what_is_in_view(opened):
    opened.item("scroll").setProperty("contentY", 5000)
    opened.item("prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(opened.window, Qt.Key.Key_Down)
    box = opened.text.box(opened.text.current)
    assert box.top() < 5000 < box.bottom() - 20


def test_a_line_is_read_out_with_its_words_and_who_says_them(opened):
    spoken = next(s for s in opened.script.segments if s.speaker == "lord-canterville")
    opened.text.mark(spoken.id)
    opened.item("prose").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    heard = QAccessible.queryAccessibleInterface(opened.window.activeFocusItem())
    assert heard.text(QAccessible.Text.Name).startswith("“We have not cared")
    assert heard.text(QAccessible.Text.Description) == "lord-canterville"


def _drag(opened: Opened, start: str, end: str) -> None:
    left = Qt.MouseButton.LeftButton
    QTest.mousePress(opened.window, left, pos=opened.at(start, 0))
    QTest.mouseMove(opened.window, opened.at(end, 0))
    QTest.mouseMove(opened.window, opened.at(end, len(end) - 1))
    QTest.mouseRelease(opened.window, left, pos=opened.at(end, len(end) - 1))


def test_marked_words_are_copied_as_they_are_in_the_file(opened):
    _drag(opened, '"We have not cared', "in the place ourselves,")
    assert not opened.heard(), "marking words is no press"
    assert opened.text.marked
    QTest.keyClick(opened.window, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    said = '"We have not cared to live in the place ourselves'
    assert QGuiApplication.clipboard().text() == said
    QTest.keyClick(opened.window, Qt.Key.Key_Escape)
    assert not opened.text.marked


def test_words_can_be_marked_from_one_paragraph_into_the_next(opened):
    first, second = opened.chapter.paragraphs[1:3]
    text = opened.chapter.text
    _drag(opened, text[first.end - 6 : first.end], text[second.start : second.start + 10])
    assert text[slice(*opened.text.selection)] == 'terms.\n\n"We have '


def test_a_double_click_marks_a_word_and_a_third_the_paragraph(opened):
    where = opened.at("honour", 3)
    QTest.mouseClick(opened.window, Qt.MouseButton.LeftButton, pos=where)
    QTest.mouseDClick(opened.window, Qt.MouseButton.LeftButton, pos=where)
    assert opened.chapter.text[slice(*opened.text.selection)] == "honour"
    QTest.mouseClick(opened.window, Qt.MouseButton.LeftButton, pos=where)
    paragraph = opened.chapter.paragraph_at(opened.text.selection.start)
    assert opened.text.selection == (paragraph.start, paragraph.end)


def test_a_change_of_the_script_repaints_and_keeps_what_is_marked(opened):
    line = opened.script.segments[2]
    opened.text.mark(line.id)
    before, page = opened.pictures(), opened.text.page
    changed = line.model_copy(update={"speaker": "sir-simon"})
    segments = tuple(changed if s.id == line.id else s for s in opened.script.segments)
    opened.show(opened.script.model_copy(update={"segments": segments}))
    assert opened.text.page is page
    assert opened.text.current == line.id
    wait_until(lambda: opened.pictures() != before, "new pictures")
