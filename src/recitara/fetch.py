"""Downloads that can be trusted: atomic, resumable, verified, and polite to the server."""

import hashlib
import re
import time
from pathlib import Path

import httpx

from recitara.contract.wording.format import length
from recitara.internet import USER_AGENT, allow, host_of
from recitara.ports import NullProgress, Progress, RecitaraError

_CHUNK = 1 << 18
_USUAL_PAUSE_S = 30
"""For a server that is too busy and does not say for how long."""
_PATIENCE_S = 300
"""How long to wait for one file, all pauses together."""


class DownloadError(RecitaraError):
    """A file could not be downloaded or did not match its checksum."""

    server_is_out = False
    """Whether the next file from there would fare no better now: there is no connection, or the
    server has too much to do and is not helped by another question."""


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
    ``what`` names it for people. A server that asks for a pause gets it if there is a ``progress``
    to say so; without one, nobody would know why nothing happens. Raises ``OfflineError`` if
    Recitara is to stay offline.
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
        patience = _PATIENCE_S if progress else 0
        while pause := _receive_all(url, partial, report, message, patience):
            patience -= pause
            _wait(pause, report, host_of(url))
    except httpx.HTTPError as error:
        failure = DownloadError(f"Could not download {what} from {host_of(url)}: {_reason(error)}")
        failure.server_is_out = _is_out(error)
        raise failure from error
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
    Not every server listens to that condition, www.gutenberg.org for one. So the version that
    comes with the rest is compared as well.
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
        if version := _version_in(headers):
            self._version.write_text(version, encoding="ascii")

    def is_of(self, headers: httpx.Headers) -> bool:
        """Whether an answer to ``request`` is about the version that we have the beginning of."""
        # A server that kept to our condition need not repeat the version.
        return _version_in(headers) in {"", self._version.read_text(encoding="ascii")}

    def forget(self) -> None:
        """Delete it."""
        self.path.unlink(missing_ok=True)
        self._version.unlink(missing_ok=True)


def _version_in(headers: httpx.Headers) -> str:
    """Return the mark by which a file with these very bytes is known, or ``""``."""
    tag = headers.get("etag", "")
    # A weak tag promises the same content but not the same bytes.
    version = headers.get("last-modified", "") if not tag or tag.startswith("W/") else tag
    return version if version.isascii() else ""


def _receive_all(url: str, partial: _Partial, report: Progress, name: str, patience: int) -> int:
    """Receive a file, or return for how many seconds the server wants to be left alone."""
    try:
        # A second time only if what we had turned out to be the beginning of something else.
        if not _receive(url, partial, report, name):
            partial.forget()
            _receive(url, partial, report, name)
    except httpx.HTTPStatusError as error:
        pause = _pause_asked_for(error.response)
        if not pause or pause > patience:
            raise
        return pause
    return 0


def _pause_asked_for(response: httpx.Response) -> int:
    """Return the seconds after which a busy server may be asked again; 0 if it is not busy."""
    if response.status_code not in {429, 503}:
        return 0
    asked = response.headers.get("retry-after", "").strip()
    if not asked.isdecimal():
        # Hugging Face says it like this: "resolvers";r=0;t=48
        found = re.search(r";\s*t=(\d+)", response.headers.get("ratelimit", ""))
        asked = found[1] if found else str(_USUAL_PAUSE_S)
    return max(int(asked), 1)


def _wait(seconds: int, report: Progress, host: str) -> None:
    """Leave the server alone. Whoever watches is told every second, and can stop it."""
    for left in range(seconds, 0, -1):
        report.update("download", 0, 0, f"{host} asks for a pause. Going on in {left} s")
        time.sleep(1)


def _is_out(error: httpx.HTTPError) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return _pause_asked_for(error.response) > 0
    return isinstance(error, httpx.TransportError)


def _reason(error: httpx.HTTPError) -> str:
    if not isinstance(error, httpx.HTTPStatusError):
        return str(error) or type(error).__name__
    if pause := _pause_asked_for(error.response):
        return (
            f"the server has too much to do and asks for a pause of {length(pause)}. "
            "Try again after that. What has arrived is kept."
        )
    return f"the server answered {error.response.status_code} {error.response.reason_phrase}"


def _receive(url: str, partial: _Partial, report: Progress, name: str) -> bool:
    """Receive all of a file or the rest of it. ``False`` if the rest does not fit what we have."""
    have = partial.size
    # Packed for the way, the bytes would be others than those we count and continue.
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity", **partial.request()}
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60) as response:
        place = response.headers.get("content-range", "")
        if response.status_code == 416:  # Perhaps everything had arrived already.
            return place == f"bytes */{have}" and partial.is_of(response.headers)
        response.raise_for_status()
        if response.status_code == 206:
            if not (place.startswith(f"bytes {have}-") and partial.is_of(response.headers)):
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
