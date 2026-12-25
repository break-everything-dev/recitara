"""Finding and fetching books, without touching the network."""

import gzip
import os
import time
from pathlib import Path

import httpx
import pytest
import respx

from recitara.ingest import gutenberg
from recitara.ingest.catalogue import search
from recitara.internet import PROJECT, OfflineError
from recitara.ports import RecitaraError

CATALOGUE = """Text#,Type,Issued,Title,Language,Authors,Subjects,LoCC,Bookshelves
7,Text,2000-01-01,"A Companion to the Canterville Ghost",en,"Critic, A.",,,
14522,Text,2004-12-30,The Canterville Ghost,en,"Wilde, Oscar, 1854-1900; Smith, W. [Illustrator]",,,
20,Sound,2000-01-01,The Canterville Ghost,en,"Wilde, Oscar",,,
30,Text,2000-01-01,"Les Misérables",fr,"Hugo, Victor, 1802-1885",,,
"""
CATALOGUE_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv.gz"
BOOK = "https://www.gutenberg.org/cache/epub/5/"


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("RECITARA_OFFLINE", raising=False)
    return tmp_path / "home"


def offered(text: str = CATALOGUE) -> respx.Route:
    return respx.get(CATALOGUE_URL).respond(content=gzip.compress(text.encode()))


@respx.mock
def test_search_ranks_the_book_itself_first_and_downloads_the_catalogue_once() -> None:
    route = offered()
    found = search("canterville ghost")
    assert [(b.id, b.author) for b in found] == [(14522, "Oscar Wilde"), (7, "A. Critic")]
    assert [b.title for b in search("miserables hugo")] == ["Les Misérables"]
    assert route.call_count == 1


@respx.mock
def test_what_is_searched_for_stays_on_this_computer() -> None:
    offered()  # Any other address would fail this test.
    search("a very private wish")
    assert [str(call.request.url) for call in respx.calls] == [CATALOGUE_URL]


@respx.mock
def test_gutenberg_learns_who_is_asking_and_where_to_complain() -> None:
    offered()
    respx.get(BOOK + "pg5.txt").respond(text="…")
    search("ghost")
    gutenberg.download(5, Path(os.environ["RECITARA_HOME"]))
    agents = {call.request.headers["User-Agent"] for call in respx.calls}
    assert len(agents) == 1
    assert PROJECT in agents.pop()


@respx.mock
def test_the_catalogue_is_renewed_once_a_week_and_an_old_one_beats_none(home: Path) -> None:
    folder = home / "catalogue"
    folder.mkdir(parents=True)
    old = folder / "pg_catalog.csv"  # as earlier versions kept it
    old.write_text(CATALOGUE, encoding="utf-8")
    route = offered(CATALOGUE.replace("Les Misérables", "Notre-Dame"))
    assert search("miserables")
    assert not route.called

    long_ago = time.time() - 8 * 24 * 3600
    os.utime(old, (long_ago, long_ago))
    assert "week old" in gutenberg.describe_catalogue().state
    route.side_effect = httpx.ConnectError("")
    assert search("miserables")
    route.side_effect = None
    assert search("notre dame")
    assert not old.exists()


READ = """Text#,Type,Issued,Title,Language,Authors,Subjects,LoCC,Bookshelves
800,Text,2000-01-01,"Dickens: A Study",en,"Critic, A.",,,Category: Biographies
900,Text,2000-01-01,Holiday Romance,en,"Dickens, Charles, 1812-1870",,,Category: Novels
46,Text,2000-01-01,A Christmas Carol,en,"Dickens, Charles",,,Christmas; Best Books Ever
47,Text,2000-01-01,Weihnachtslied,de,"Dickens, Charles",,,Christmas; Best Books Ever
19337,Text,2000-01-01,A Christmas Carol,en,"Dickens, Charles",,,
"""


@respx.mock
def test_a_name_finds_what_its_bearer_is_read_for() -> None:
    offered(READ)
    found = [b.id for b in search("dickens")]
    assert found[:2] == [46, 900], "what stands on shelves, then other books by him"
    assert found[-1] == 47, "a translation"


@respx.mock
def test_search_that_cannot_reach_gutenberg_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    respx.get(CATALOGUE_URL).mock(side_effect=httpx.ConnectError("no route"))
    with pytest.raises(RecitaraError, match=r"catalogue of Project Gutenberg from www\.gutenberg"):
        search("anything")
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    with pytest.raises(OfflineError, match="did not download the catalogue"):
        search("anything")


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


@respx.mock
def test_without_a_connection_it_is_not_tried_in_other_formats(tmp_path: Path) -> None:
    route = respx.get(url__startswith=BOOK).mock(side_effect=httpx.ConnectError("no route"))
    with pytest.raises(RecitaraError, match="Check your connection"):
        gutenberg.download(5, tmp_path)
    assert route.call_count == 1
