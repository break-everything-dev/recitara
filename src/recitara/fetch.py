"""Downloads that can be trusted: atomic, resumable, verified."""

import hashlib
from pathlib import Path

import httpx

from recitara.internet import USER_AGENT, allow, host_of
from recitara.ports import NullProgress, Progress, RecitaraError

_CHUNK = 1 << 18


class DownloadError(RecitaraError):
    """A file could not be downloaded or did not match its checksum."""


def fetch(
    url: str,
    target: Path,
    *,
    sha256: str | None = None,
    progress: Progress | None = None,
    what: str = "",
) -> Path:
    """Download ``url`` to ``target`` unless it is already there, and return ``target``.

    A partial download is resumed next time. The file appears under its final name only
    once it is complete and, if ``sha256`` is given, verified. ``what`` names it for people.
    Raises ``OfflineError`` if Recitara is to stay offline.
    """
    if target.exists():
        return target
    what = what or target.name
    allow(url, f"download {what}")
    report = progress or NullProgress()
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    have = partial.stat().st_size if partial.exists() else 0
    headers = {"User-Agent": USER_AGENT, **({"Range": f"bytes={have}-"} if have else {})}
    try:
        with httpx.stream(
            "GET", url, headers=headers, follow_redirects=True, timeout=60
        ) as response:
            if response.status_code == 416:  # the partial file was already complete
                have = 0
            else:
                response.raise_for_status()
                resumed = response.status_code == 206
                done = have if resumed else 0
                total = done + int(response.headers.get("content-length", 0))
                with partial.open("ab" if resumed else "wb") as file:
                    for chunk in response.iter_bytes(_CHUNK):
                        file.write(chunk)
                        done += len(chunk)
                        report.update("download", done, max(total, done), target.name)
    except httpx.HTTPError as error:
        raise DownloadError(f"Could not download {what} from {host_of(url)}: {error}") from error
    if sha256 is not None and _digest(partial) != sha256:
        partial.unlink()
        raise DownloadError(f"{what} arrived damaged. Please try again.")
    partial.replace(target)
    return target


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
