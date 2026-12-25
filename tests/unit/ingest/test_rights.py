"""Some books of Project Gutenberg are under copyright, and whoever adds one is told."""

from pathlib import Path

import pytest
from books import PROSE, gutenberg, omitted, spoken, write

from recitara.domain.book import OmissionReason
from recitara.ingest import load_book

BODY = f"CHAPTER I\n\n{PROSE}\n\nCHAPTER II\n\n{PROSE}"
NOTICE = "*** This is a COPYRIGHTED Project Gutenberg eBook. Details Below. ***"
OLDER = "**This is a _copyrighted_ Project Gutenberg eBook, Details Below**"


def with_notice(notice: str) -> str:
    return f"{notice}\n***   Please keep to what this file says.   ***\n\n{gutenberg(BODY)}"


@pytest.mark.parametrize("notice", [NOTICE, OLDER])
def test_a_notice_at_the_beginning_is_passed_on(tmp_path: Path, notice: str) -> None:
    book = load_book([write(tmp_path, "b.txt", with_notice(notice))])
    (said,) = (w for w in book.warnings if "copyright" in w)
    assert "read it before you pass an audiobook on" in said
    # It is not read aloud, and it can still be looked up.
    assert notice not in spoken(book)
    assert notice in omitted(book, OmissionReason.LICENCE_BOILERPLATE)


def test_the_notice_is_found_in_a_web_page(tmp_path: Path) -> None:
    page = (
        f'<html><head><title>The Lane</title></head><body><section id="pg-header"><p>{NOTICE}</p>'
        f"</section><h2>Chapter I</h2><p>{PROSE}</p></body></html>"
    )
    book = load_book([write(tmp_path, "b.html", page)])
    assert any("under copyright" in warning for warning in book.warnings)
    assert NOTICE not in spoken(book)


def test_all_other_books_come_without_such_a_word(tmp_path: Path) -> None:
    ordinary = load_book([write(tmp_path, "b.txt", gutenberg(BODY))])
    # Somebody in a novel may say it, too.
    told = f"{BODY}\n\n“This is a copyrighted Project Gutenberg eBook,” he read."
    novel = load_book([write(tmp_path, "c.txt", gutenberg(told))])
    assert not any("copyright" in w for book in (ordinary, novel) for w in book.warnings)
