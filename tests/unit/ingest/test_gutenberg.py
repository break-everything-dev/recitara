"""Finding and fetching books, without touching the network."""

from pathlib import Path

import httpx
import pytest
import respx

from recitara.ingest import gutenberg
from recitara.ingest.catalogue import parse_feed, search
from recitara.ports import RecitaraError

CATALOGUE = """Text#,Type,Issued,Title,Language,Authors,Subjects,LoCC,Bookshelves
7,Text,2000-01-01,"A Companion to the Canterville Ghost",en,"Critic, A.",,,
14522,Text,2004-12-30,The Canterville Ghost,en,"Wilde, Oscar, 1854-1900; Smith, W. [Illustrator]",,,
20,Sound,2000-01-01,The Canterville Ghost,en,"Wilde, Oscar",,,
30,Text,2000-01-01,"Les Misérables",fr,"Hugo, Victor, 1802-1885",,,
"""
CSV_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"
BOOK = "https://www.gutenberg.org/cache/epub/5/"
FEED = "https://www.gutenberg.org/ebooks/search.opds/"


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))


@respx.mock
def test_search_ranks_the_book_itself_first_and_downloads_the_catalogue_once() -> None:
    route = respx.get(CSV_URL).respond(text=CATALOGUE)
    respx.get(url__startswith=FEED).respond(503)  # without it the catalogue ranks alone
    found = search("canterville ghost")
    assert [(b.id, b.author) for b in found] == [(14522, "Oscar Wilde"), (7, "A. Critic")]
    assert [b.title for b in search("miserables hugo")] == ["Les Misérables"]
    assert route.call_count == 1


ALICE = """Text#,Type,Issued,Title,Language,Authors
20000,Text,2000-01-01,Alice,en,"Nobody, A."
11,Text,2000-01-01,Alice's Adventures in Wonderland,en,"Carroll, Lewis"
"""


@respx.mock
def test_search_puts_the_most_read_match_first() -> None:
    respx.get(CSV_URL).respond(text=ALICE)
    feed = respx.get(url__startswith=FEED).respond(
        text='<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
        "<id>https://www.gutenberg.org/ebooks/11.opds</id><title>Alice</title></entry></feed>"
    )
    assert [b.id for b in search("alice")] == [11, 20000]
    assert "sort_order=downloads" in str(feed.calls.last.request.url)
    feed.respond(503)
    assert [b.id for b in search("alice")] == [11, 20000]


@respx.mock
def test_search_uses_the_feed_when_the_catalogue_cannot_be_had() -> None:
    feed = (
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<entry><id>https://www.gutenberg.org/ebooks/search.opds/?sort=title</id>"
        "<title>Sort</title></entry>"
        "<entry><id>https://www.gutenberg.org/ebooks/14522.opds</id>"
        "<title>The Canterville Ghost</title><content>Oscar Wilde</content></entry></feed>"
    )
    respx.get(CSV_URL).respond(503)
    respx.get(url__startswith="https://www.gutenberg.org/ebooks/search.opds/").respond(text=feed)
    assert gutenberg.search("canterville") == parse_feed(feed.encode())
    assert [b.id for b in gutenberg.search("canterville")] == [14522]


@respx.mock
def test_search_that_cannot_reach_gutenberg_says_so() -> None:
    respx.get(url__startswith="https://www.gutenberg.org/").mock(side_effect=httpx.ConnectError(""))
    with pytest.raises(RecitaraError, match="try again later"):
        gutenberg.search("anything")


@respx.mock
def test_download_prefers_text_and_falls_back_to_epub(tmp_path: Path) -> None:
    respx.get(BOOK + "pg5.txt").respond(404)
    respx.get(BOOK + "pg5-images-3.epub").respond(content=b"PK")
    assert gutenberg.download(5, tmp_path) == tmp_path / "pg5.epub"


@respx.mock
def test_download_of_a_missing_book_is_explained(tmp_path: Path) -> None:
    respx.get(url__startswith=BOOK).respond(404)
    with pytest.raises(RecitaraError, match="book 5"):
        gutenberg.download(5, tmp_path)
