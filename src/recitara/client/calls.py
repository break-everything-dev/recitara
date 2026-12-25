"""One request and its answer: retrying, versions, errors."""

import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from typing import Any, Generic, TypeVar, cast
from urllib.parse import quote

import httpx
from pydantic import TypeAdapter, ValidationError

from recitara.contract.errors import ErrorMessage, NotFoundError
from recitara.domain.base import Model
from recitara.ports import RecitaraError

T = TypeVar("T")
Params = Mapping[str, str | int | bool | Sequence[int]]
Renew = Callable[[bool], httpx.Client]
"""Finds the service again after it went away; ``True`` allows starting another one."""


class ServiceGoneError(RecitaraError):
    """The background service is not running, or it stopped in the middle of an answer."""


@dataclass(frozen=True, slots=True)
class Versioned(Generic[T]):
    """A value and the name of its version.

    Pass ``version`` as ``based_on`` with a change, and the change is refused with a
    ``ChangedMeanwhileError`` if somebody else was faster. Every change answers with the
    version it led to. Lines, sounds and scenes go by the version of their chapter's script.
    """

    value: T
    version: str


def at(*parts: str | int) -> str:
    """Build a path from its parts. No part can lead somewhere else."""
    names = [str(part) for part in parts]
    for name in names:
        if name in {"", ".", ".."} or "/" in name:
            raise NotFoundError(f"There is nothing called “{name}”.")
    return "/api/" + "/".join(quote(name, safe="") for name in names)


class SharedLine:
    """A connection that several threads use. The last one to finish closes it.

    It must not be closed under a thread that is reading. That does not wake the thread, and as
    soon as the system gives the number of the socket to something else, the thread waits for that
    instead, possibly for ever.
    """

    def __init__(self, http: httpx.Client) -> None:
        self._http = http
        self._users = 0
        self._over = False
        self._lock = threading.Lock()

    @contextmanager
    def used(self) -> Iterator[httpx.Client]:
        """Lend the connection for one request and its answer."""
        with self._lock:
            if self._over:
                raise httpx.ConnectError("another thread has closed the connection")
            self._users += 1
        try:
            yield self._http
        finally:
            with self._lock:
                self._users -= 1
                last = self._over and not self._users
            if last:
                self._http.close()

    def close(self) -> None:
        """Lend it to nobody any more, and close it as soon as nobody uses it."""
        with self._lock:
            self._over = True
            unused = not self._users
        if unused:
            self._http.close()


class Calls:
    """What the calls to all resources have in common. May be used from several threads."""

    def __init__(self, http: httpx.Client, *, renew: Renew | None = None) -> None:
        self._line = SharedLine(http)
        self._renew = renew
        self._renewing = threading.Lock()
        self._closed = threading.Event()

    def _ask(
        self,
        method: str,
        path: str,
        *,
        body: Model | None = None,
        params: Params | None = None,
        based_on: str | None = None,
    ) -> httpx.Response:
        """Send a request, once more if it cannot have arrived, and return a good answer."""
        # A patch must not mention what it leaves alone. Elsewhere it makes no difference.
        content = body.model_dump_json(exclude_unset=method == "PATCH") if body else None
        headers = {"Content-Type": "application/json"} if body else {}
        if based_on is not None:
            headers["If-Match"] = f'"{based_on}"'
        line = self._line
        for last_try in (False, True):
            try:
                with line.used() as http:
                    answer = http.request(
                        method, path, content=content, params=params, headers=headers
                    )
            except httpx.TransportError as error:
                harmless = method == "GET" or isinstance(error, httpx.ConnectError)
                if last_try or not harmless or isinstance(error, httpx.TimeoutException):
                    raise gone(error) from error
            else:
                if last_try or answer.status_code != httpx.codes.UNAUTHORIZED:
                    return good(answer)
            line = self._renewed(line)
        raise AssertionError("unreachable")

    def _renewed(self, old: SharedLine, *, start: bool = True) -> SharedLine:
        """Return a connection to the service that runs now."""
        with self._renewing:
            if self._line is old:  # Otherwise another thread has done it already.
                # Whoever has hung up does not want another service started.
                if self._renew is None or self._closed.is_set():
                    raise ServiceGoneError("The background service is not running any more.")
                self._line = SharedLine(self._renew(start))
                old.close()
                if self._closed.is_set():  # Meanwhile, and it has not seen the new one.
                    self._line.close()
            return self._line

    def _get(self, kind: type[T], path: str, params: Params | None = None) -> T:
        return decode(kind, self._ask("GET", path, params=params))

    def _send(self, method: str, kind: type[T], path: str, body: Model | None = None) -> T:
        return decode(kind, self._ask(method, path, body=body))

    def _get_versioned(self, kind: type[T], path: str) -> Versioned[T]:
        return _versioned(kind, self._ask("GET", path))

    def _change(
        self, method: str, kind: type[T], path: str, body: Model | None, based_on: str | None
    ) -> Versioned[T]:
        return _versioned(kind, self._ask(method, path, body=body, based_on=based_on))


def version_in(answer: httpx.Response) -> str:
    """Return the version an answer names."""
    tag: str = answer.headers.get("ETag", "")
    return tag.strip('"')


def decode(kind: type[T], answer: httpx.Response) -> T:
    """Read the body of an answer."""
    return understood(kind, answer.content)


def understood(kind: type[T], data: bytes) -> T:
    """Read what the service sent."""
    try:
        value: T = _adapter(cast("Any", kind)).validate_json(data)
    except ValidationError as error:
        raise RecitaraError(
            "The background service seems to be another version of Recitara. End it with "
            "`recitara service stop` and try again."
        ) from error
    return value


@cache
def _adapter(kind: Any) -> TypeAdapter[Any]:
    return TypeAdapter(kind)


def _versioned(kind: type[T], answer: httpx.Response) -> Versioned[T]:
    return Versioned(decode(kind, answer), version_in(answer))


def good(answer: httpx.Response) -> httpx.Response:
    """Return the answer, or raise the error it describes."""
    if answer.is_success:
        return answer
    try:
        message = ErrorMessage.model_validate_json(answer.content)
    except ValidationError:
        raise RecitaraError(
            f"The background service gave an answer that makes no sense ({answer.status_code})."
        ) from None
    raise message.error()


def gone(error: httpx.TransportError) -> ServiceGoneError:
    """Say what a broken connection means."""
    if isinstance(error, httpx.TimeoutException):
        return ServiceGoneError("The background service takes too long to answer.")
    return ServiceGoneError(
        "The background service stopped before it had answered. Try again; if it happens "
        "again, the log may say why."
    )
