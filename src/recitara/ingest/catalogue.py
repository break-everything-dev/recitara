"""Searching Project Gutenberg: its offline catalogue first, its search feed if need be.

The catalogue is one file that Gutenberg publishes for programs to use, so searching it
locally costs their site one download a week.
"""

import csv
import re
import time
import unicodedata
from collections.abc import Iterable, Iterator
from pathlib import Path
from urllib.parse import quote_plus

import httpx

from recitara.domain.base import Model
from recitara.fetch import DownloadError, fetch
from recitara.ingest.archive import xml
from recitara.paths import home_dir
from recitara.ports import Progress, RecitaraError

SITE = "https://www.gutenberg.org"
USER_AGENT = "recitara (audiobook maker; one book at a time, at the user's request)"
_CATALOGUE_URL = f"{SITE}/cache/epub/feeds/pg_catalog.csv"
_WEEK = 7 * 24 * 3600


class CatalogueEntry(Model):
    """One book in Project Gutenberg."""

    id: int
    title: str
    author: str = ""
    language: str = "en"
    url: str


def entry(ebook_id: int, title: str, author: str = "", language: str = "en") -> CatalogueEntry:
    """Make an entry with its web address."""
    return CatalogueEntry(
        id=ebook_id,
        title=title,
        author=author,
        language=language,
        url=f"{SITE}/ebooks/{ebook_id}",
    )


def search(
    query: str, *, limit: int = 20, progress: Progress | None = None
) -> list[CatalogueEntry]:
    """Find books whose title and author contain every word of ``query``, best first.

    The catalogue says nothing about how much a book is read, so Gutenberg's own search is
    asked for its most downloaded matches, and those come first.
    """
    words = _words(query)
    if not words or limit < 1:
        return []
    try:
        catalogue = _cached_catalogue(progress)
    except (DownloadError, OSError):
        return _search_feed(query)[:limit]
    with catalogue.open(encoding="utf-8", newline="") as file:
        found = rank(_rows(csv.DictReader(file)), words)
    popular = _most_read(query)
    found.sort(key=lambda item: popular.get(item.id, len(popular)))  # stable: ties keep rank
    return found[:limit]


def _most_read(query: str) -> dict[int, int]:
    """Where each of the most downloaded matches stands; nothing if that cannot be asked."""
    try:
        feed = _search_feed(query, timeout=5)
    except RecitaraError:
        return {}
    return {item.id: place for place, item in enumerate(feed)}


def _cached_catalogue(progress: Progress | None) -> Path:
    """The local copy, refreshed weekly. A stale copy beats none."""
    path = home_dir() / "catalogue" / "pg_catalog.csv"
    if path.exists() and time.time() - path.stat().st_mtime < _WEEK:
        return path
    fresh = path.with_suffix(".new")
    fresh.unlink(missing_ok=True)  # a finished download from an interrupted refresh
    try:
        fetch(_CATALOGUE_URL, fresh, progress=progress).replace(path)
    except (DownloadError, OSError):
        if not path.exists():
            raise
    return path


def _rows(rows: Iterable[dict[str, str]]) -> Iterator[CatalogueEntry]:
    for row in rows:
        if row.get("Type") != "Text" or not row.get("Text#", "").isdigit():
            continue
        yield entry(
            int(row["Text#"]),
            " ".join(row.get("Title", "").split()),
            _authors(row.get("Authors", "")),
            row.get("Language", "").split(";")[0].strip() or "en",
        )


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


def _words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in folded if not unicodedata.combining(c))
    owned = re.sub(r"['’]s\b", "", plain)  # "alice" must find "Alice's Adventures"
    return re.findall(r"[^\W_]+", owned.replace("’", "").replace("'", ""))


def rank(entries: Iterable[CatalogueEntry], words: list[str]) -> list[CatalogueEntry]:
    """Keep the entries that match every word, the likeliest first."""
    found: list[tuple[tuple[bool, bool, bool, bool, int], CatalogueEntry]] = []
    for item in entries:
        title, author = _words(item.title), _words(item.author)
        if not all(word in title or word in author for word in words):
            continue
        in_title = [word for word in words if word in title]
        english = item.language == "en"
        main = _words(re.split(r"[;:]", item.title)[0])
        opening = main[1:] if main[:1] in (["the"], ["a"], ["an"]) else main
        named = title == in_title == words or (english and main in (words, in_title))
        score = (
            # The query names exactly this book. A mere series name does so only in English,
            # and a single word is too little to name one.
            named and len(words) > 1,
            bool(in_title),
            english,
            opening[: len(in_title)] == in_title,
            -item.id,  # the older of two editions is usually the standard one
        )
        found.append((score, item))
    return [item for _, item in sorted(found, key=lambda pair: pair[0], reverse=True)]


def _search_feed(query: str, timeout: float = 30) -> list[CatalogueEntry]:
    """Gutenberg's OPDS search, most downloaded first."""
    address = f"{SITE}/ebooks/search.opds/?query={quote_plus(query)}&sort_order=downloads"
    try:
        response = httpx.get(
            address, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=timeout
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise RecitaraError(
            f"Project Gutenberg cannot be searched just now ({error}). Please try again later."
        ) from error
    return parse_feed(response.content)


def parse_feed(data: bytes) -> list[CatalogueEntry]:
    """Read the books out of an OPDS search result."""
    atom = {"a": "http://www.w3.org/2005/Atom"}
    found = []
    for node in xml(data, "the search result").findall("a:entry", atom):
        match = re.search(r"/ebooks/(\d+)\.opds", node.findtext("a:id", "", atom))
        if not match:  # navigation entries such as "sort by title"
            continue
        found.append(
            entry(
                int(match[1]),
                node.findtext("a:title", "", atom).strip(),
                node.findtext("a:content", "", atom).strip(),
            )
        )
    return found
