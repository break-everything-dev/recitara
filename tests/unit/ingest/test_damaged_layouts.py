"""Valid but unusual files that once lost text, or read it twice."""

import zipfile
from pathlib import Path

import pytest
from books import omitted, spoken, titles, write

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason
from recitara.ingest import load_book
from recitara.ports import RecitaraError

FILES = {"01.txt": "The first part.", "02.rtf": "{\\rtf1 Lost.}", "03.txt": "The third part."}


@pytest.mark.parametrize("zipped", [False, True])
def test_a_file_that_cannot_be_read_is_reported(tmp_path: Path, zipped: bool) -> None:
    path = tmp_path / ("book.zip" if zipped else "book")
    if zipped:
        with zipfile.ZipFile(path, "w") as archive:
            for name, text in FILES.items():
                archive.writestr(name, text)
    else:
        path.mkdir()
        for name, text in FILES.items():
            write(path, name, text)
    book = load_book([path])
    assert "02.rtf" in omitted(book, OmissionReason.SKIPPED_FILE)
    assert any("02.rtf" in warning for warning in book.warnings)


def test_an_empty_file_among_several_is_reported(tmp_path: Path) -> None:
    files = [write(tmp_path, "1.txt", "Words."), write(tmp_path, "2.txt", "")]
    assert "2.txt" in omitted(load_book(files), OmissionReason.SKIPPED_FILE)


def test_a_word_text_box_is_read_once(tmp_path: Path) -> None:
    box = "<w:txbxContent><w:p><w:r><w:t>Boxed.</w:t></w:r></w:p></w:txbxContent>"
    document = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        "<w:body><w:p><w:r><w:t>Start.</w:t></w:r><w:r><mc:AlternateContent>"
        f"<mc:Choice>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p></w:body></w:document>"
    )
    path = tmp_path / "a.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", document)
    assert spoken(load_book([path])).count("Boxed.") == 1


def test_html_may_leave_the_head_open(tmp_path: Path) -> None:
    text = "<html><head><title>T</title><body><h1>One</h1><p>First text.</p></body></html>"
    assert "First text." in spoken(load_book([write(tmp_path, "a.html", text)]))


def test_html_paragraphs_may_be_left_open(tmp_path: Path) -> None:
    text = "<body><h1>One</h1><p>Before.<p class='pagenum'>12<p>After the number.</body>"
    book = load_book([write(tmp_path, "a.html", text)])
    assert "After the number." in spoken(book)
    assert omitted(book, OmissionReason.PAGE_NUMBER) == "12"


def test_the_author_is_taken_from_the_page(tmp_path: Path) -> None:
    text = "<head><meta name='author' content='Ann Writer'></head><body><p>Words.</p></body>"
    assert load_book([write(tmp_path, "a.html", text)]).metadata.author == "Ann Writer"


def test_a_pattern_that_matches_nothing_is_an_error(tmp_path: Path) -> None:
    path = write(tmp_path, "a.txt", "One.\n\nTwo.")
    with pytest.raises(RecitaraError, match="chapter pattern"):
        load_book([path], options=IngestOptions(chapter_pattern="^Part "))
    assert titles(load_book([path]))
