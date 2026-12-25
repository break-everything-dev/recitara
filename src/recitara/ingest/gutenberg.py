"""A polite client for Project Gutenberg: one book at a time, because a person asked for it.

Its website is meant for people and not for programs, so nothing here fetches more than somebody
with a browser would. ``docs/input-formats.md`` says what their rules ask for and how we keep them.
"""

from pathlib import Path

import httpx

from recitara.fetch import DownloadError, fetch
from recitara.ingest.catalogue import SITE, describe_catalogue, fetch_catalogue, search
from recitara.ports import Progress, RecitaraError

__all__ = ["describe_catalogue", "download", "fetch_catalogue", "search"]

_CHOICES = (
    ("pg{id}.txt", "pg{id}.txt"),
    ("pg{id}-images-3.epub", "pg{id}.epub"),
    ("pg{id}.epub", "pg{id}.epub"),
)


def download(ebook_id: int, dest_dir: Path, *, progress: Progress | None = None) -> Path:
    """Fetch one book into ``dest_dir``: UTF-8 plain text if there is one, else EPUB."""
    if ebook_id < 1:
        raise RecitaraError("A Project Gutenberg book number is a positive whole number.")
    what = f"book {ebook_id} of Project Gutenberg"
    for remote, local in _CHOICES:
        url = f"{SITE}/cache/epub/{ebook_id}/{remote.format(id=ebook_id)}"
        target = dest_dir / local.format(id=ebook_id)
        try:
            return fetch(url, target, progress=progress, what=what)
        except DownloadError as error:
            if not _is_not_there(error):
                raise RecitaraError(f"{error}. Check your connection, and try again.") from error
    raise RecitaraError(
        f"Project Gutenberg has no book {ebook_id} as text or EPUB. Check the number."
    )


def _is_not_there(error: DownloadError) -> bool:
    """Tell a book that does not exist in this format from a server that cannot be reached."""
    cause = error.__cause__
    return isinstance(cause, httpx.HTTPStatusError) and cause.response.status_code in {403, 404}
