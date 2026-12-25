"""Searching Project Gutenberg in its catalogue, on this computer.

Gutenberg publishes the catalogue as one file for programs to use, new once a week. We fetch it when
somebody searches for the first time and again once it is a week old. What is searched for never
leaves this computer. The search on their website is for people: ``robots.txt`` closes it to
programs, and asking it for every search would add nothing but the order of the results.
"""

import csv
import gzip
import math
import re
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from recitara.contract.downloads import CATALOGUE, Download
from recitara.contract.services import CatalogueEntry
from recitara.fetch import DownloadError, fetch
from recitara.internet import OfflineError, host_of
from recitara.paths import home_dir
from recitara.ports import NullProgress, Progress

SITE = "https://www.gutenberg.org"
_FILE = "pg_catalog.csv.gz"
_URL = f"{SITE}/cache/epub/feeds/{_FILE}"
_NAME = "the catalogue of Project Gutenberg"
_SIZE_MB = 5.6
_WEEK_S = 7 * 24 * 3600


def entry(ebook_id: int, title: str, author: str = "", language: str = "en") -> CatalogueEntry:
    """Make an entry with its web address."""
    return CatalogueEntry(
        id=ebook_id,
        title=title,
        author=author,
        language=language,
        url=f"{SITE}/ebooks/{ebook_id}",
    )


# --- The file ------------------------------------------------------------------------------


def describe_catalogue() -> Download:
    """Say what fetching the catalogue means, and whether it is here."""
    kept = _kept()
    return Download(
        id=CATALOGUE,
        name=_NAME,
        about="With it, books are found without asking anybody.",
        size_mb=_SIZE_MB,
        hosts=(host_of(SITE),),
        here=kept is not None,
        state="It is more than a week old; the next search renews it"
        if kept and not _is_fresh(kept)
        else "",
    )


def fetch_catalogue(progress: Progress | None = None) -> None:
    """Fetch the catalogue unless a fresh one is here."""
    kept = _kept()
    if kept is None or not _is_fresh(kept):
        _renewed(progress or NullProgress())


def _folder() -> Path:
    return home_dir() / "catalogue"


def _kept() -> Path | None:
    """Return the newest copy. Earlier versions of Recitara kept it unpacked."""
    copies = [path for path in _folder().glob("pg_catalog.csv*") if path.suffix in {".csv", ".gz"}]
    return max(copies, key=lambda path: path.stat().st_mtime, default=None)


def _is_fresh(path: Path) -> bool:
    return time.time() - path.stat().st_mtime < _WEEK_S


def _renewed(progress: Progress | None) -> Path:
    path = _folder() / _FILE
    fresh = path.with_suffix(".new")
    fresh.unlink(missing_ok=True)  # a finished download from an interrupted refresh
    fetch(_URL, fresh, progress=progress, what=_NAME).replace(path)
    path.with_suffix("").unlink(missing_ok=True)  # the unpacked one from before
    return path


def _current(progress: Progress | None) -> Path:
    """Return the local copy, renewed if it is a week old. A stale copy beats none."""
    kept = _kept()
    if kept and _is_fresh(kept):
        return kept
    try:
        return _renewed(progress)
    except (DownloadError, OfflineError, OSError):
        if kept is None:
            raise
        return kept


def _opened(path: Path) -> TextIO:
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open(encoding="utf-8", newline="")


# --- The search ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Row:
    """A book, with what tells something about how much it is read."""

    entry: CatalogueEntry
    shelves: int = 0
    """On how many shelves somebody has put it by hand, like “Best Books Ever Listings”."""


def search(
    query: str, *, limit: int = 20, progress: Progress | None = None
) -> list[CatalogueEntry]:
    """Find books whose title and author contain every word of ``query``, best first."""
    words = _words(query)
    if not words or limit < 1:
        return []
    with _opened(_current(progress)) as file:
        return _ranked(_rows(csv.DictReader(file), words), words)[:limit]


def _rows(rows: Iterable[dict[str, str]], words: list[str]) -> Iterator[_Row]:
    """Yield the books that may match. Looking at nearly 80,000 of them closely takes seconds."""
    for row in rows:
        if row.get("Type") != "Text" or not (row.get("Text#") or "").isdigit():
            continue
        letters = _folded(f"{row.get('Title')} {row.get('Authors')}")
        if not all(word in letters for word in words):
            continue
        book = entry(
            int(row["Text#"]),
            " ".join((row.get("Title") or "").split()),
            _authors(row.get("Authors") or ""),
            (row.get("Language") or "").split(";")[0].strip() or "en",
        )
        shelves = (row.get("Bookshelves") or "").split(";")
        # Categories were given to every book by a program, so they say nothing about it.
        by_hand = [s for s in shelves if s.strip() and not s.strip().startswith("Category:")]
        yield _Row(book, len(by_hand))


def _authors(listed: str) -> str:
    """``Wilde, Oscar, 1854-1900; Goldsmith, Wallace [Illustrator]`` to ``Oscar Wilde``."""
    names = []
    for person in listed.split(";"):
        if "[" in person:  # illustrators, translators, editors
            continue
        parts = [p.strip() for p in person.split(",")]
        parts = [p for p in parts if p and not re.search(r"\d", p)]
        if parts:
            names.append(" ".join(parts[1:] + parts[:1]))
    return ", ".join(names)


def _plain(text: str) -> str:
    """Return a text without capitals and accents."""
    if text.isascii():
        return text.lower()
    folded = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in folded if not unicodedata.combining(c))


def _folded(text: str) -> str:
    return _plain(text).replace("’", "").replace("'", "")


def _words(text: str) -> list[str]:
    owned = re.sub(r"['’]s\b", "", _plain(text))  # "alice" must find "Alice's Adventures"
    return re.findall(r"[^\W_]+", owned.replace("’", "").replace("'", ""))


def _main_title(title: str) -> list[str]:
    return _words(re.split(r"[;:]", title)[0])


def _ranked(rows: Iterable[_Row], words: list[str]) -> list[CatalogueEntry]:
    """Keep the books that match every word, the likeliest first."""
    found = []
    for row in rows:
        title, author = _words(row.entry.title), _words(row.entry.author)
        if all(word in title or word in author for word in words):
            found.append((row, title, author))
    editions = Counter(_work(row.entry) for row, _, _ in found)
    is_a_name = any(_is_by(author, words) for _, _, author in found)

    def merit(match: tuple[_Row, list[str], list[str]]) -> tuple[bool, bool, float, int]:
        row, title, author = match
        book = row.entry
        in_title = [word for word in words if word in title]
        english = book.language == "en"
        main = _main_title(book.title)
        opening = main[1:] if main[:1] in (["the"], ["a"], ["an"]) else main
        named = title == in_title == words or (
            english and (main in (words, in_title) or opening in (words, in_title))
        )
        # Nobody tells us how often a book is read. But what is read a lot is on many shelves and
        # there in several editions, and was among the first to be put online. Compared with the
        # downloads that Gutenberg counts, five of the most read are found among twenty results
        # nearly always (docs/input-formats.md).
        read = (
            min(row.shelves, 4)
            + 0.6 * min(editions[_work(book)] - 1, 4)
            - 0.5 * math.log2(book.id + 500)
            + (3 if _is_by(author, words) else 0)
            + (2 if in_title and opening[: len(in_title)] == in_title else 0)
        )
        # The query names exactly this book. A mere series name does so only in English, a single
        # word is too little to name one, and who looks for a writer means more than the books
        # that are called after them.
        return named and len(words) > 1 and not is_a_name, english, read, -book.id

    return [row.entry for row, _, _ in sorted(found, key=merit, reverse=True)]


def _work(book: CatalogueEntry) -> tuple[tuple[str, ...], str]:
    return tuple(_main_title(book.title)), book.author


def _is_by(author: list[str], words: list[str]) -> bool:
    """Whether the query is somebody's name: with the surname, which stands last."""
    return bool(author) and author[-1] in words and all(word in author for word in words)
