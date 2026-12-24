"""Which lines begin a chapter."""

from pathlib import Path

import pytest
from books import PROSE, gutenberg, of_kind, omitted, titles, write

from recitara.contract.projects import IngestOptions
from recitara.desktop.bridge.incoming import look_into
from recitara.desktop.model.chapter_pattern import preview_pattern
from recitara.domain.book import Book, OmissionReason, ParagraphKind
from recitara.ingest import load_book
from recitara.ports import RecitaraError


def load(tmp_path: Path, text: str, options: IngestOptions | None = None) -> Book:
    return load_book([write(tmp_path, "book.txt", text)], options=options)


def chapters(*headings: str) -> str:
    return "\n\n\n\n".join(f"{heading}\n\n{PROSE}" for heading in headings)


@pytest.mark.parametrize(
    "headings",
    [
        ("CHAPTER I.", "CHAPTER II.", "CHAPTER III."),
        ("Chapter 1. The Door", "Chapter 2. The Stair", "Chapter 3. The Roof"),
        ("STAVE ONE", "STAVE TWO", "STAVE THREE"),
        ("I", "II", "III"),
        ("1", "2", "3"),
        ("I. THE DOOR", "II. THE STAIR", "III. THE ROOF"),
        ("THE DOOR", "THE STAIR", "THE ROOF"),
    ],
)
def test_common_heading_styles_are_recognised(tmp_path: Path, headings: tuple[str, ...]) -> None:
    book = load(tmp_path, chapters(*headings))
    assert titles(book) == list(headings)
    assert of_kind(book, ParagraphKind.HEADING) == list(headings)


def test_a_heading_may_take_two_lines_or_two_paragraphs(tmp_path: Path) -> None:
    book = load(tmp_path, chapters("CHAPTER I.\nThe Door", "CHAPTER II.\n\nThe Stair"))
    assert titles(book) == ["CHAPTER I. The Door", "CHAPTER II. The Stair"]
    assert of_kind(book, ParagraphKind.HEADING) == [
        "CHAPTER I.",
        "The Door",
        "CHAPTER II.",
        "The Stair",
    ]


def test_contents_decide_and_are_not_read(tmp_path: Path) -> None:
    """Numbered sections inside titled stories must not become chapters."""
    story = f"I.\n\n{PROSE}\n\nII.\n\n{PROSE}"
    text = gutenberg(
        "THE LANE\n\nby A. Writer\n\nContents\n\n   I.     A Door\n   II.    A Stair\n\n\n\n\n"
        f"I. A DOOR\n\n\n{story}\n\n\n\n\nII. A STAIR\n\n\n{story}"
    )
    book = load(tmp_path, text)
    assert titles(book) == ["I. A DOOR", "II. A STAIR"]
    assert "A Stair" in omitted(book, OmissionReason.TABLE_OF_CONTENTS)
    assert "by A. Writer" in omitted(book, OmissionReason.TITLE_PAGE)


def test_stories_titled_in_capitals_keep_their_numbered_sections(tmp_path: Path) -> None:
    story = f"I\n\n{PROSE}\n\nII\n\n{PROSE}"
    text = f"THE DOOR\n\n\n{story}\n\n\n\nTHE STAIR\n\n\n{story}"
    assert titles(load(tmp_path, text)) == ["THE DOOR", "THE STAIR"]


def test_prefaces_are_chapters_and_the_title_page_is_not(tmp_path: Path) -> None:
    text = gutenberg(
        "A TITLE\n\nby Someone\n\n\n\nPREFACE\n\n" + PROSE + "\n\n\n\n" + chapters("I", "II")
    )
    assert titles(load(tmp_path, text)) == ["PREFACE", "I", "II"]


def test_an_opening_without_a_heading_is_still_read(tmp_path: Path) -> None:
    opening = "\n\n".join([PROSE, PROSE, PROSE])
    book = load(tmp_path, f"{opening}\n\n\n\n{chapters('Chapter 1', 'Chapter 2')}")
    assert titles(book) == ["Opening", "Chapter 1", "Chapter 2"]


def test_a_short_unheaded_opening_in_the_users_own_file_is_read(tmp_path: Path) -> None:
    opening = (
        "Nobody in our family will tell this story, so I suppose that it falls to me to do it, "
    )
    opening += "and I mean to do it only once."
    book = load(tmp_path, f"{opening}\n\n\n\n{chapters('Chapter 1', 'Chapter 2')}")
    assert book.chapters[0].text.startswith("Nobody")


def test_part_headings_join_the_chapter_that_follows(tmp_path: Path) -> None:
    text = f"BOOK ONE\n\n\n{chapters('CHAPTER I', 'CHAPTER II')}\n\n\n\nBOOK TWO\n\n\n" + chapters(
        "CHAPTER I"
    )
    assert titles(load(tmp_path, text)) == [
        "BOOK ONE: CHAPTER I",
        "CHAPTER II",
        "BOOK TWO: CHAPTER I",
    ]


@pytest.mark.parametrize(
    "trap",
    [
        "1. A lamp.\n\n2. A rope.\n\n3. A key.",
        "I\n\nThat was all she wrote.",
        "“STOP!”\n\n“NO!”",
        "Chapter 3 of the report said otherwise, as I recall.",
    ],
)
def test_lookalikes_are_not_headings(tmp_path: Path, trap: str) -> None:
    assert len(load(tmp_path, f"{PROSE}\n\n{trap}\n\n{PROSE}").chapters) == 1


def test_a_book_without_chapters_is_one_chapter(tmp_path: Path) -> None:
    book = load(tmp_path, f"{PROSE}\n\n{PROSE}")
    assert titles(book) == ["book"]


def test_a_users_pattern_wins(tmp_path: Path) -> None:
    text = f"Day the first\n{PROSE}\n\nChapter 9\n\n{PROSE}\n\nDay the second\n{PROSE}"
    book = load(tmp_path, text, IngestOptions(chapter_pattern=r"^Day the"))
    assert titles(book) == ["Day the first", "Day the second"]


def test_a_broken_pattern_is_explained(tmp_path: Path) -> None:
    with pytest.raises(RecitaraError, match="chapter pattern"):
        load(tmp_path, PROSE, IngestOptions(chapter_pattern="("))


@pytest.mark.parametrize("ending", [".txt", ".md"])
def test_what_the_window_shows_of_a_pattern_is_what_comes_out(tmp_path: Path, ending: str) -> None:
    text = f"Day 1\n{PROSE}\n\nChapter 9\n\n{PROSE}\nDay 2\n{PROSE}\n\nDay 3\n{PROSE}"
    path = tmp_path / f"days{ending}"
    path.write_text(text, encoding="utf-8")
    incoming = look_into([path])
    shown = preview_pattern(incoming.text, r"^Day \d", in_blocks=incoming.in_blocks).matches
    made = load_book([path], options=IngestOptions(chapter_pattern=r"^Day \d"))
    # Markdown joins the lines of a paragraph.
    assert [heading.text for heading in shown] == [c.text[:5] for c in made.chapters]
    assert len(shown) == (3 if ending == ".txt" else 2)


@pytest.mark.parametrize("pattern", ["^([A-Z]+ ?)+$", r"(\w+\s*)+:", "^(([A-Z ])*)*$"])
def test_a_pattern_that_would_take_for_ever_is_refused(tmp_path: Path, pattern: str) -> None:
    text = f"THIS BOOK IS FOR THE USE OF ANYONE ANYWHERE, AT NO COST.\n\n{PROSE}"
    with pytest.raises(RecitaraError, match="would take for ever"):
        load(tmp_path, text, IngestOptions(chapter_pattern=pattern))


def test_a_pattern_with_a_repeated_group_is_fine_if_it_is_quick(tmp_path: Path) -> None:
    text = f"Of the door\n\n{PROSE}\n\nOf the stair behind it\n\n{PROSE}"
    book = load(tmp_path, text, IngestOptions(chapter_pattern=r"^Of( [a-z]+)+$"))
    assert titles(book) == ["Of the door", "Of the stair behind it"]


def test_a_heading_drawn_inside_a_picture_survives(tmp_path: Path) -> None:
    text = f"[Illustration: ·THE LANE·\n\n\nChapter I.]\n\n{PROSE}\n\nChapter II.\n\n{PROSE}"
    assert titles(load(tmp_path, text)) == ["Chapter I.", "Chapter II."]


def test_transcribers_notes_are_not_read(tmp_path: Path) -> None:
    text = f"{PROSE}\n\n\n\n\nTranscriber’s Notes:\n\nSpelling was kept."
    book = load(tmp_path, text)
    assert "Spelling" in omitted(book, OmissionReason.TRANSCRIBER_NOTE)
