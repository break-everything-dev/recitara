"""A download is the whole of one version of a file, however often it was interrupted."""

import re
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from recitara.fetch import DownloadError, fetch

OLD = b"In the beginning was the old text, and it was long enough to be cut in two." * 40
NEW = b"What stands here now is something else altogether, and of another length." * 47


class Shelf:
    """A server with one file on it, as servers for files behave."""

    def __init__(self) -> None:
        self.content = OLD
        self.version = {"ETag": '"one"'}
        self.breaks_after: int | None = None
        self.asked: list[dict[str, str]] = []
        self.knows_ranges = True
        self.keeps_to_conditions = True
        self.pauses: list[dict[str, str]] = []
        """Headers with which it asks to be left alone, before it answers."""
        shelf = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                shelf.answer(self)

            def log_message(self, *_: object) -> None:
                """Say nothing."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/book.txt"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answer(self, request: BaseHTTPRequestHandler) -> None:
        self.asked.append(dict(request.headers))
        if self.pauses:
            request.send_response(429)
            for name, value in {**self.pauses.pop(0), "Content-Length": "0"}.items():
                request.send_header(name, value)
            request.end_headers()
            return
        size, start = len(self.content), 0
        wanted = re.fullmatch(r"bytes=(\d+)-", request.headers.get("Range", ""))
        current = request.headers.get("If-Range") in {None, *self.version.values()}
        current = current or not self.keeps_to_conditions
        if wanted and current and self.knows_ranges:
            start = int(wanted[1])
            if start >= size:
                request.send_response(416)
                request.send_header("Content-Range", f"bytes */{size}")
                request.send_header("Content-Length", "0")
                request.end_headers()
                return
            request.send_response(206)
            request.send_header("Content-Range", f"bytes {start}-{size - 1}/{size}")
        else:
            request.send_response(200)
        for name, value in self.version.items():
            request.send_header(name, value)
        request.send_header("Content-Length", str(size - start))
        request.end_headers()
        end, self.breaks_after = self.breaks_after or size, None
        request.wfile.write(self.content[start:end])
        request.close_connection = True


@pytest.fixture(autouse=True)
def _write_often(monkeypatch: pytest.MonkeyPatch) -> None:
    """Small files are written in one piece otherwise, and could not be cut in two."""
    monkeypatch.setattr("recitara.fetch._CHUNK", 100)


@pytest.fixture
def shelf() -> Iterator[Shelf]:
    shelf = Shelf()
    yield shelf
    shelf.server.shutdown()
    shelf.server.server_close()


@pytest.fixture
def target(tmp_path: Path) -> Path:
    return tmp_path / "books" / "book.txt"


def interrupted(shelf: Shelf, target: Path, after: int = 1000) -> None:
    shelf.breaks_after = after
    with pytest.raises(DownloadError):
        fetch(shelf.url, target)
    assert not target.exists()


def test_the_rest_is_fetched_if_the_file_is_still_the_same(shelf: Shelf, target: Path) -> None:
    interrupted(shelf, target)
    assert fetch(shelf.url, target).read_bytes() == OLD
    assert shelf.asked[1]["Range"] == "bytes=1000-"
    assert shelf.asked[1]["If-Range"] == '"one"'
    assert [file.name for file in target.parent.iterdir()] == ["book.txt"]


VERSIONS = pytest.mark.parametrize(
    ("first", "second"),
    [
        ({"ETag": '"one"'}, {"ETag": '"two"'}),
        (
            {"Last-Modified": "Mon, 07 Dec 2026 10:00:00 GMT"},
            {"Last-Modified": "Tue, 08 Dec 2026 10:00:00 GMT"},
        ),
        ({"ETag": 'W/"one"'}, {"ETag": 'W/"two"'}),
        ({}, {}),
    ],
)


@VERSIONS
def test_a_file_that_has_changed_is_fetched_anew_and_whole(
    shelf: Shelf, target: Path, first: dict[str, str], second: dict[str, str]
) -> None:
    shelf.version = first
    interrupted(shelf, target)
    shelf.content, shelf.version = NEW, second
    assert fetch(shelf.url, target).read_bytes() == NEW


@VERSIONS
def test_a_server_that_continues_whatever_it_is_told_is_found_out(
    shelf: Shelf, target: Path, first: dict[str, str], second: dict[str, str]
) -> None:
    shelf.version, shelf.keeps_to_conditions = first, False
    interrupted(shelf, target)
    shelf.content, shelf.version = NEW, second
    assert fetch(shelf.url, target).read_bytes() == NEW


def test_a_rest_that_does_not_name_its_version_is_taken(shelf: Shelf, target: Path) -> None:
    interrupted(shelf, target)
    shelf.keeps_to_conditions, shelf.version = False, {}
    assert fetch(shelf.url, target).read_bytes() == OLD
    assert len(shelf.asked) == 2


def test_a_file_that_became_shorter_is_not_taken_for_complete(shelf: Shelf, target: Path) -> None:
    interrupted(shelf, target, after=2500)
    shelf.content = NEW[:900]  # And the server forgot to give it another mark.
    assert fetch(shelf.url, target).read_bytes() == NEW[:900]


def test_a_file_that_had_arrived_completely_is_not_fetched_again(
    shelf: Shelf, target: Path
) -> None:
    interrupted(shelf, target)
    target.with_name("book.txt.part").write_bytes(OLD)
    assert fetch(shelf.url, target).read_bytes() == OLD
    assert len(shelf.asked) == 2


def test_a_beginning_of_unknown_origin_is_thrown_away(shelf: Shelf, target: Path) -> None:
    target.parent.mkdir()
    target.with_name("book.txt.part").write_bytes(b"something from long ago")
    assert fetch(shelf.url, target).read_bytes() == OLD
    assert "Range" not in shelf.asked[0]


def test_a_server_that_cannot_continue_sends_everything(shelf: Shelf, target: Path) -> None:
    interrupted(shelf, target)
    shelf.knows_ranges = False
    assert fetch(shelf.url, target).read_bytes() == OLD


def test_files_are_asked_for_as_they_are(shelf: Shelf, target: Path) -> None:
    """Packed for the way, a file has other bytes, and a range would mean those."""
    fetch(shelf.url, target)
    assert shelf.asked[0]["Accept-Encoding"] == "identity"


def test_a_wrong_checksum_leaves_nothing_behind(shelf: Shelf, target: Path) -> None:
    with pytest.raises(DownloadError, match="arrived damaged"):
        fetch(shelf.url, target, sha256="0" * 64)
    assert list(target.parent.iterdir()) == []


class Told:
    """Somebody who watches."""

    def __init__(self) -> None:
        self.words: list[str] = []

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        self.words.append(message)


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """How long we would have waited."""
    naps: list[float] = []
    monkeypatch.setattr("recitara.fetch.time.sleep", naps.append)
    return naps


def test_a_server_that_asks_for_a_pause_gets_it(
    shelf: Shelf, target: Path, slept: list[float]
) -> None:
    shelf.pauses = [{"Retry-After": "3"}, {"RateLimit": '"resolvers";r=0;t=48'}, {}]
    told = Told()
    assert fetch(shelf.url, target, progress=told).read_bytes() == OLD
    assert sum(slept) == 3 + 48 + 30
    assert told.words[0] == "127.0.0.1 asks for a pause. Going on in 3 s"


def test_nobody_waits_without_knowing_why(shelf: Shelf, target: Path, slept: list[float]) -> None:
    shelf.pauses = [{"Retry-After": "48"}]
    with pytest.raises(DownloadError, match=r"asks for a pause of 48 sec\. Try again after that"):
        fetch(shelf.url, target)
    assert slept == []


def test_a_pause_of_an_hour_is_left_to_the_person(
    shelf: Shelf, target: Path, slept: list[float]
) -> None:
    shelf.pauses = [{"Retry-After": "3600"}]
    with pytest.raises(DownloadError, match="asks for a pause of 1 h 00 min"):
        fetch(shelf.url, target, progress=Told())
    assert slept == []
