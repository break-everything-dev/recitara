"""How plain text becomes the canonical text."""

from pathlib import Path

import pytest
from books import (
    FLOWED,
    PROSE,
    gutenberg,
    of_kind,
    omitted,
    paragraphs,
    spoken,
    write,
)

from recitara.contract.projects import IngestOptions
from recitara.domain.book import Book, OmissionReason, ParagraphKind
from recitara.ingest import load_book


def load(tmp_path: Path, text: str | bytes, options: IngestOptions | None = None) -> Book:
    return load_book([write(tmp_path, "book.txt", text)], options=options)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252", "utf-16", "utf-16-le"])
def test_the_usual_encodings_give_the_same_characters(tmp_path: Path, encoding: str) -> None:
    text = "“Café,” she said — naïvely."
    assert spoken(load(tmp_path, text.encode(encoding))) == text


def test_wrapped_lines_are_joined_and_paragraphs_separated_by_one_blank_line(
    tmp_path: Path,
) -> None:
    book = load(tmp_path, f"{PROSE}\n\n\n\n{PROSE}\r\n")
    assert spoken(book) == f"{FLOWED}\n\n{FLOWED}"


def test_punctuation_and_spacing_inside_a_line_are_untouched(tmp_path: Path) -> None:
    text = "\"Well--\" said he.  'Tis  odd... isn't it?"
    assert spoken(load(tmp_path, text)) == text


def test_a_dash_at_the_margin_does_not_gain_a_space(tmp_path: Path) -> None:
    text = f"{PROSE} He stopped--\nand then, as he was a well-\nknown coward, he ran."
    assert "stopped--and then" in spoken(load(tmp_path, text))
    assert "well-known" in spoken(load(tmp_path, text))


def test_verse_keeps_its_lines(tmp_path: Path) -> None:
    verse = "Come down, come down,\nThe night is brown,\nAnd all the town\nIs sleeping."
    indented = "\n".join("    " + line for line in verse.split("\n"))
    book = load(tmp_path, f"{PROSE}\n\n{indented}\n\n{PROSE}")
    assert of_kind(book, ParagraphKind.VERSE) == [verse]


def test_a_letters_sign_off_keeps_its_lines(tmp_path: Path) -> None:
    sign_off = "Your affectionate brother,\nRobert"
    book = load(tmp_path, f"{PROSE}\n\n{sign_off}")
    assert of_kind(book, ParagraphKind.LETTER) == [sign_off]


def test_italic_and_bold_markers_become_emphasis(tmp_path: Path) -> None:
    book = load(tmp_path, "It was _very_ odd, =most= odd. The _Pequod_'s boat.")
    chapter = book.chapters[0]
    assert chapter.text == "It was very odd, most odd. The Pequod's boat."
    assert [chapter.slice(e.start, e.end) for e in chapter.emphasis] == ["very", "most", "Pequod"]


def test_italics_may_run_across_paragraphs(tmp_path: Path) -> None:
    book = load(tmp_path, "_Sir--\n\nI have read the story._\n\nYes.")
    chapter = book.chapters[0]
    assert "_" not in chapter.text
    assert [chapter.slice(e.start, e.end) for e in chapter.emphasis] == [
        "Sir--",
        "I have read the story.",
    ]


def test_scene_breaks_stay_as_break_paragraphs(tmp_path: Path) -> None:
    book = load(tmp_path, f"{PROSE}\n\n       *       *       *       *\n\n{PROSE}")
    assert of_kind(book, ParagraphKind.BREAK) == ["*       *       *       *"]


def test_each_paragraph_knows_its_line_in_the_file(tmp_path: Path) -> None:
    text = gutenberg("[Illustration:\n\n A house\n]\n\nFirst.\n\nSecond.")
    book = load(tmp_path, text)
    lines = text.split("\n")
    for chapter in book.chapters:
        for paragraph in chapter.paragraphs:
            here = lines[paragraph.source.line - 1]
            assert here == chapter.slice(paragraph.start, paragraph.end)


def test_gutenberg_furniture_is_left_out_and_reported(tmp_path: Path) -> None:
    body = (
        "[Illustration: THE [OLD] HOUSE\n\n  of 1850 ]\n\n"
        f"{PROSE}[1] [Pg 4] {{5}}\n\n[Footnote 1: A note.]"
    )
    book = load(tmp_path, gutenberg(body))
    assert spoken(book) == FLOWED
    assert "OLD" in omitted(book, OmissionReason.ILLUSTRATION)
    assert "A note." in omitted(book, OmissionReason.FOOTNOTE)
    assert "[Pg 4]" in omitted(book, OmissionReason.PAGE_NUMBER)
    assert "Small print." in omitted(book, OmissionReason.LICENCE_BOILERPLATE)
    assert (book.metadata.title, book.metadata.author, book.metadata.language) == (
        "The Lane",
        "A. Writer",
        "en",
    )
    assert book.metadata.source_url == "https://www.gutenberg.org/ebooks/99"


def test_footnotes_and_captions_are_read_on_request(tmp_path: Path) -> None:
    body = f"[Illustration: The old house]\n\n{PROSE}[1]\n\n[Footnote 1: A note.]"
    book = load(tmp_path, body, IngestOptions(read_footnotes=True, read_captions=True))
    assert "The old house" in spoken(book)
    assert "[Footnote 1: A note.]" in spoken(book)


def test_bracketed_numbers_are_text_when_the_book_has_no_footnotes(tmp_path: Path) -> None:
    assert spoken(load(tmp_path, "Exhibit [1] was a glove.")) == "Exhibit [1] was a glove."


def test_the_users_title_and_author_win(tmp_path: Path) -> None:
    book = load(tmp_path, gutenberg(PROSE), IngestOptions(title="Mine", author="Me"))
    assert (book.metadata.title, book.metadata.author) == ("Mine", "Me")


def test_an_unwrapped_file_has_a_paragraph_per_line(tmp_path: Path) -> None:
    book = load(tmp_path, f"{FLOWED}\n{FLOWED}\n")
    assert paragraphs(book.chapters[0]) == [FLOWED, FLOWED]
