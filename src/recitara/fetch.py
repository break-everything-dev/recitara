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

    A partial download is resumed next time, unless the file has changed on the server. The file
    appears under its final name only once it is complete and, if ``sha256`` is given, verified.
    ``what`` names it for people. Raises ``OfflineError`` if Recitara is to stay offline.
    """
    if target.exists():
        return target
    what = what or target.name
    allow(url, f"download {what}")
    message = f"{what}, from {host_of(url)}"
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = _Partial(target)
    report = progress or NullProgress()
    try:
        # A second time only if what we had turned out to be the beginning of something else.
        if not _receive(url, partial, report, message):
            partial.forget()
            _receive(url, partial, report, message)
    except httpx.HTTPError as error:
        raise DownloadError(f"Could not download {what} from {host_of(url)}: {error}") from error
    if sha256 is not None and _digest(partial.path) != sha256:
        partial.forget()
        raise DownloadError(f"{what} arrived damaged. Please try again.")
    partial.path.replace(target)
    partial.forget()
    return target


class _Partial:
    """The beginning of a file, and which version of the file it is the beginning of.

    Files change on their servers. The end of a new version behind the beginning of an old one
    would be a file that never existed, so we go on only if the server says that ours is current.
    """

    def __init__(self, target: Path) -> None:
        self.path = target.with_name(target.name + ".part")
        self._version = target.with_name(target.name + ".part-version")

    @property
    def size(self) -> int:
        """How much there is that can be continued."""
        known = self._version.exists() and self.path.exists()
        return self.path.stat().st_size if known else 0

    def request(self) -> dict[str, str]:
        """Return the headers that ask for the rest, or for everything if it has changed."""
        if not self.size:
            return {}
        version = self._version.read_text(encoding="ascii")
        return {"Range": f"bytes={self.size}-", "If-Range": version}

    def begin(self, headers: httpx.Headers) -> None:
        """Note the version that is about to arrive. Without a mark it cannot be continued."""
        self.forget()
        tag = headers.get("etag", "")
        # A weak tag promises the same content but not the same bytes.
        version = headers.get("last-modified", "") if not tag or tag.startswith("W/") else tag
        if version and version.isascii():
            self._version.write_text(version, encoding="ascii")

    def forget(self) -> None:
        """Delete it."""
        self.path.unlink(missing_ok=True)
        self._version.unlink(missing_ok=True)


def _receive(url: str, partial: _Partial, report: Progress, name: str) -> bool:
    """Receive all of a file or the rest of it. ``False`` if the rest does not fit what we have."""
    have = partial.size
    # Packed for the way, the bytes would be others than those we count and continue.
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity", **partial.request()}
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60) as response:
        place = response.headers.get("content-range", "")
        if response.status_code == 416:
            return bool(place == f"bytes */{have}")  # Everything had arrived already.
        response.raise_for_status()
        if response.status_code == 206:
            if not place.startswith(f"bytes {have}-"):
                return False
            done = have
        else:
            partial.begin(response.headers)
            done = 0
        total = done + int(response.headers.get("content-length", 0))
        with partial.path.open("ab" if done else "wb") as file:
            for chunk in response.iter_bytes(_CHUNK):
                file.write(chunk)
                done += len(chunk)
                report.update("download", done, max(total, done), name)
    return True


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
