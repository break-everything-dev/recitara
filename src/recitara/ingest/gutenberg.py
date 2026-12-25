"""A polite client for Project Gutenberg: single downloads, started by a person.

Gutenberg's robot policy does not allow bulk fetching from the main site; anyone who
needs many books must use a mirror.
"""

from pathlib import Path

from recitara.fetch import DownloadError, fetch
from recitara.ingest.catalogue import SITE, search
from recitara.ports import Progress, RecitaraError

__all__ = ["download", "search"]

_CHOICES = (
    ("pg{id}.txt", "pg{id}.txt"),
    ("pg{id}-images-3.epub", "pg{id}.epub"),
    ("pg{id}.epub", "pg{id}.epub"),
)


def download(ebook_id: int, dest_dir: Path, *, progress: Progress | None = None) -> Path:
    """Fetch one book into ``dest_dir``: UTF-8 plain text if there is one, else EPUB."""
    if ebook_id < 1:
        raise RecitaraError("A Project Gutenberg book number is a positive whole number.")
    failure: DownloadError | None = None
    for remote, local in _CHOICES:
        url = f"{SITE}/cache/epub/{ebook_id}/{remote.format(id=ebook_id)}"
        try:
            return fetch(
                url,
                dest_dir / local.format(id=ebook_id),
                progress=progress,
                what=f"Project Gutenberg book {ebook_id}",
            )
        except DownloadError as error:
            failure = error
    raise RecitaraError(
        f"Project Gutenberg book {ebook_id} could not be downloaded. Check the number and "
        f"your connection. ({failure})"
    )
