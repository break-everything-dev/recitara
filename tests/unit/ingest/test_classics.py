"""Layouts of real books that once gave wrong chapters, reduced to a few lines each."""

from pathlib import Path

import pytest
from books import PROSE, gutenberg, omitted, spoken, titles, write

from recitara.domain.book import Book, OmissionReason
from recitara.ingest import load_book

LONG = f"{PROSE}\n\n{PROSE}"


def load(tmp_path: Path, body: str) -> Book:
    return load_book([write(tmp_path, "book.txt", gutenberg(body))])


def chapters(*headings: str) -> str:
    return "\n\n\n\n".join(f"{heading}\n\n{LONG}" for heading in headings)


def test_a_heading_worded_unlike_the_contents_is_still_found(tmp_path: Path) -> None:
    contents = "Contents\n\n Chapter I The Road\n Chapter II The Guard\n Chapter III The City"
    headings = (
        "Chapter I\nThe Road",
        "Chapter II\nThe Guardian of the Gate",
        "Chapter III\nA City",
    )
    book = load(tmp_path, f"{contents}\n\n\n\n{chapters(*headings)}")
    assert len(book.chapters) == 3
    assert not book.warnings


def test_a_long_summary_on_the_heading_line_does_not_hide_the_chapter(tmp_path: Path) -> None:
    summary = "TREATS OF THE PLACE WHERE THE BOY WAS BORN, AND OF ALL THAT CAME OF HIS BIRTH THERE"
    headings = [f"CHAPTER {number}. {summary}" for number in ("I", "II", "III")]
    assert len(load(tmp_path, chapters(*headings)).chapters) == 3


def test_a_contents_list_in_columns_without_a_header_is_not_read(tmp_path: Path) -> None:
    listing = "\n".join(f"{number}      THE DOOR" for number in ("I", "II", "III", "IV", "V", "VI"))
    headings = [f"CHAPTER {number}" for number in ("I", "II", "III", "IV", "V", "VI")]
    book = load(tmp_path, f"{listing}\n\n\n\n{chapters(*headings)}")
    assert titles(book) == headings
    assert "THE DOOR" in omitted(book, OmissionReason.TABLE_OF_CONTENTS)


def test_a_listing_of_keyword_headings_is_not_a_run_of_chapters(tmp_path: Path) -> None:
    listing = "\n\n".join(f"CHAPTER {number}. The Door" for number in ("I", "II", "III", "IV"))
    headings = [f"CHAPTER {number}." for number in ("I", "II", "III", "IV")]
    book = load(tmp_path, f"{listing}\n\n\n\n{chapters(*headings)}")
    assert titles(book) == headings


def test_acts_named_by_ordinal_are_found(tmp_path: Path) -> None:
    headings = ["FIRST ACT", "SECOND ACT", "THIRD ACT"]
    assert titles(load(tmp_path, chapters(*headings))) == headings


def test_volumes_that_start_over_keep_every_chapter(tmp_path: Path) -> None:
    text = (
        f"VOLUME I\n\n\n{chapters('CHAPTER I', 'CHAPTER II')}\n\n\n\n"
        f"VOLUME II\n\n\n{chapters('CHAPTER I', 'CHAPTER II')}"
    )
    assert titles(load(tmp_path, text)) == [
        "VOLUME I: CHAPTER I",
        "CHAPTER II",
        "VOLUME II: CHAPTER I",
        "CHAPTER II",
    ]


def test_a_conclusion_close_under_the_text_is_its_own_chapter(tmp_path: Path) -> None:
    text = chapters("CHAPTER I", "CHAPTER II") + f"\n\nCONCLUSION\n\n{LONG}"
    assert titles(load(tmp_path, text)) == ["CHAPTER I", "CHAPTER II", "CONCLUSION"]


def test_closing_footnotes_and_the_printers_name_are_not_read(tmp_path: Path) -> None:
    text = (
        chapters("CHAPTER I", "CHAPTER II")
        + "\n\n\n\nFOOTNOTES:\n\n[1] A lamp of the old kind.\n\n\n\n"
        + "THE END\n\n\n\nPRINTED BY CHARLES WHITTINGHAM AND CO."
    )
    book = load(tmp_path, text)
    assert "A lamp of the old kind" not in spoken(book)
    assert "WHITTINGHAM" in omitted(book, OmissionReason.MARKUP)
    assert "WHITTINGHAM" not in spoken(book)


def test_the_title_page_is_left_out_but_not_the_first_heading(tmp_path: Path) -> None:
    text = f"THE LANE\n\nby Ann Writer\n\n\n\nTHE DOOR\n\n\n{LONG}\n\n\n\nTHE STAIR\n\n\n{LONG}"
    book = load(tmp_path, text)
    assert titles(book) == ["THE DOOR", "THE STAIR"]
    assert "by Ann Writer" in omitted(book, OmissionReason.TITLE_PAGE)


def test_a_gap_in_the_numbers_is_said(tmp_path: Path) -> None:
    book = load(tmp_path, chapters("CHAPTER I", "CHAPTER II", "CHAPTER IV"))
    assert any("jump from 2 to 4" in warning for warning in book.warnings)


def test_contents_entries_without_a_chapter_are_said(tmp_path: Path) -> None:
    contents = "Contents\n\n" + "\n".join(f" Chapter {n}" for n in ("I", "II", "III", "IV", "V"))
    book = load(tmp_path, f"{contents}\n\n\n\n{chapters('Chapter I', 'Chapter II', 'Chapter III')}")
    assert "The contents page lists 5 chapters, 3 were found." in book.warnings


def test_a_signature_at_the_end_is_not_a_chapter(tmp_path: Path) -> None:
    contents = "Contents\n\n CHAPTER I\n CHAPTER II\n ANN WRITER"
    text = chapters("CHAPTER I", "CHAPTER II") + "\n\nANN WRITER\n\nTHE END"
    assert titles(load(tmp_path, f"{contents}\n\n\n\n{text}")) == ["CHAPTER I", "CHAPTER II"]


def test_a_part_named_by_ordinal_joins_the_chapter_after_it(tmp_path: Path) -> None:
    text = f"FIRST PART\n\n\n{chapters('CHAPTER I', 'CHAPTER II')}"
    assert titles(load(tmp_path, text)) == ["FIRST PART: CHAPTER I", "CHAPTER II"]


def test_the_author_comes_from_the_title_page_when_nothing_else_names_one(tmp_path: Path) -> None:
    path = write(tmp_path, "lane.txt", f"THE LANE\n\nby Ann Writer\n\n\n\n{chapters('I', 'II')}")
    assert load_book([path]).metadata.author == "Ann Writer"


@pytest.mark.parametrize(
    ("top", "title", "author"),
    [
        ("THE LAMP OF THE LANE\n\nby Ann Writer", "The Lamp of the Lane", "Ann Writer"),
        ("The Fox and the Crow\n\nby Aesop", "The Fox and the Crow", "Aesop"),
        ("The Fox\nby Aesop", "The Fox", "Aesop"),
        ("He came by night, and left\nby Monday\nas he had said.", "fox", ""),
        ("Preface\n\nIt was cold. " + "word " * 20 + "\n\nby Ann Writer", "fox", "Ann Writer"),
    ],
)
def test_the_title_above_the_author_beats_the_name_of_the_file(
    tmp_path: Path, top: str, title: str, author: str
) -> None:
    path = write(tmp_path, "fox.txt", f"{top}\n\n\n\n{chapters('CHAPTER I', 'CHAPTER II')}")
    found = load_book([path]).metadata
    assert (found.title, found.author) == (title, author)
