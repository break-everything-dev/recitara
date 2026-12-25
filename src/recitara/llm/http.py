"""One careful way to talk to a language model service.

Retries what is worth retrying, explains what is not, and never lets a key into a message.
"""

import json
import random
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from recitara.internet import USER_AGENT, allow, is_here
from recitara.ports import LanguageModelError

_ATTEMPTS = 5
_LONGEST_WAIT_S = 120.0
_RETRY_STATUSES = {408, 409, 429}
_WITHOUT = (
    "A model on this computer can read the book instead, for example with Ollama, or the rules, "
    "without any model."
)


class RejectedRequestError(LanguageModelError):
    """The service understood us and said no (HTTP 400, 404, 413, 422 or 501).

    Providers catch this to try again without an optional feature an older or smaller
    server does not know.
    """

    def __init__(self, message: str, *, status: int, detail: str) -> None:
        super().__init__(message)
        self.status = status
        self.detail = detail


class Service:
    """A JSON API at one address."""

    def __init__(
        self,
        name: str,
        base_url: str,
        *,
        headers: Mapping[str, str] | None = None,
        secret: str = "",
        timeout_s: float = 600,
        start_hint: str = "",
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self._secret = secret
        self._start_hint = start_hint
        self._sleep = sleep
        self._timeout_s = timeout_s
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, **(headers or {})},
            timeout=httpx.Timeout(timeout_s, connect=20),
            # A system-wide proxy cannot reach the user's own machine.
            trust_env=not is_here(self.base_url),
        )

    def get(self, path: str) -> dict[str, Any]:
        """GET a JSON object."""
        with self._exchange("GET", path, None) as response:
            return self._decode(response.read())

    def post(self, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        """POST a JSON object and return the JSON object that comes back."""
        with self._exchange("POST", path, payload) as response:
            return self._decode(response.read())

    def post_lines(self, path: str, payload: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
        """POST and yield one JSON object per line as they arrive.

        A slow computer may need half an hour for one answer. Reading it as it is written
        means the timeout applies to silence, not to the whole answer.
        """
        with self._exchange("POST", path, payload) as response:
            try:
                for line in response.iter_lines():
                    if line.strip():
                        yield self._decode(line.encode())
            except httpx.HTTPError as error:
                raise LanguageModelError(
                    f"{self.name} stopped in the middle of an answer ({_kind(error)})."
                ) from None

    @contextmanager
    def _exchange(
        self, method: str, path: str, payload: Mapping[str, Any] | None
    ) -> Iterator[httpx.Response]:
        response = self._send_until_accepted(method, path, payload)
        try:
            yield response
        except httpx.HTTPError as error:
            raise LanguageModelError(
                f"The connection to {self.name} broke ({_kind(error)}). Please try again."
            ) from None
        finally:
            response.close()

    def _send_until_accepted(
        self, method: str, path: str, payload: Mapping[str, Any] | None
    ) -> httpx.Response:
        allow(self.base_url, f"ask {self.name}", instead=_WITHOUT)
        for attempt in range(1, _ATTEMPTS + 1):
            last = attempt == _ATTEMPTS
            try:
                request = self._client.build_request(method, self.base_url + path, json=payload)
                response = self._client.send(request, stream=True)
            except httpx.ConnectError:
                raise LanguageModelError(self._not_running()) from None
            except (httpx.InvalidURL, httpx.UnsupportedProtocol):
                raise LanguageModelError(
                    f"{self.base_url!r} is not a usable address for {self.name}. "
                    "It should look like http://localhost:1234/v1."
                ) from None
            except httpx.HTTPError as error:
                if last:
                    raise LanguageModelError(
                        f"{self.name} did not answer within {self._timeout_s:.0f} seconds "
                        f"({_kind(error)}), {_ATTEMPTS} times in a row."
                    ) from None
                self._sleep(_backoff(attempt))
                continue
            if response.is_success:
                return response
            try:
                response.read()
            except httpx.HTTPError:
                pass  # the status alone still tells us what to do
            finally:
                response.close()
            if last or not _worth_retrying(response):
                raise self._explain(response)
            self._sleep(_wait_asked_for(response) or _backoff(attempt))
        raise AssertionError("unreachable")

    def _decode(self, body: bytes) -> dict[str, Any]:
        try:
            value = json.loads(body)
        except ValueError:
            value = None
        if not isinstance(value, dict):
            raise LanguageModelError(
                f"{self.base_url} answered, but not like {self.name} would. Is the address right?"
            )
        return value

    def _not_running(self) -> str:
        message = f"{self.name} is not running at {self.base_url}, or cannot be reached."
        return f"{message} {self._start_hint}".rstrip()

    def _explain(self, response: httpx.Response) -> LanguageModelError:
        status = response.status_code
        detail = self._redact(_detail(response))
        said = f" It said: {detail}" if detail else ""
        if status in (401, 403):
            return LanguageModelError(
                f"{self.name} refused the key. Check that it is complete and still valid.{said}"
            )
        if status == 402:
            return LanguageModelError(f"The {self.name} account cannot be charged.{said}")
        if status == 429:
            return LanguageModelError(
                f"{self.name} keeps asking us to slow down. Wait a while, or check the "
                f"spending limit of the account. Work done so far is kept.{said}"
            )
        if status >= 500 and status != 501:
            return LanguageModelError(
                f"{self.name} has a problem of its own (HTTP {status}). Try again later. "
                f"Work done so far is kept.{said}"
            )
        return RejectedRequestError(
            f"{self.name} rejected the request (HTTP {status}).{said}",
            status=status,
            detail=detail,
        )

    def _redact(self, text: str) -> str:
        return text.replace(self._secret, "[key]") if self._secret else text


def _worth_retrying(response: httpx.Response) -> bool:
    verdict: str = response.headers.get("x-should-retry", "")
    if verdict in ("true", "false"):
        return verdict == "true"
    status = response.status_code
    return status in _RETRY_STATUSES or (status >= 500 and status != 501)


def _wait_asked_for(response: httpx.Response) -> float | None:
    """Seconds from a ``Retry-After`` header, which holds a number or a date."""
    value = response.headers.get("retry-after", "").strip()
    if not value:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError):
            return None
    return min(max(seconds, 0.0), _LONGEST_WAIT_S)


def _backoff(attempt: int) -> float:
    # The random part keeps several clients from knocking at the same instant.
    return min(2.0**attempt, 30.0) * random.uniform(0.75, 1.25)


def _detail(response: httpx.Response) -> str:
    """The service's own explanation, wherever it put it."""
    try:
        body = response.json()
    except (ValueError, httpx.ResponseNotRead):
        return ""
    error = body.get("error", body) if isinstance(body, dict) else body
    if isinstance(error, dict):
        error = error.get("message") or error.get("detail") or ""
    return str(error)[:400]


def _kind(error: httpx.HTTPError) -> str:
    return type(error).__name__
