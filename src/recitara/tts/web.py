"""HTTP for remote engines: patient with busy servers, clear about everything else."""

import random
import time
from collections.abc import Mapping
from typing import Any

import httpx

from recitara.domain.engine import EngineStatus
from recitara.internet import USER_AGENT, allow, how_to_go_online, is_here, is_offline
from recitara.ports import EngineUnavailableError
from recitara.tts.clips import SpeechError

_ATTEMPTS = 5
_FIRST_WAIT_S = 1.0
_LONGEST_WAIT_S = 60.0
_TIMEOUT = httpx.Timeout(180, connect=15)


class NotOfferedError(SpeechError):
    """The server is fine but does not know this address."""


def send(
    service: str,
    method: str,
    url: str,
    *,
    headers: Mapping[str, str],
    params: Mapping[str, str | int] | None = None,
    json: Any = None,
) -> httpx.Response:
    """Send a request, retrying while the server is busy or out of order.

    ``service`` is the name used in messages. Headers carry the key, so they never are.
    Raises ``OfflineError`` if Recitara is to stay offline and the server is elsewhere.
    """
    allow(url, f"ask {service}")
    for attempt in range(1, _ATTEMPTS + 1):
        problem: str
        wait: float | None = None
        try:
            response = httpx.request(
                method,
                url,
                headers={"User-Agent": USER_AGENT, **headers},
                params=params,
                json=json,
                timeout=_TIMEOUT,
                trust_env=not is_here(url),  # A proxy cannot reach the user's own computer.
            )
        except httpx.TransportError as error:
            problem = f"could not be reached ({type(error).__name__})"
        else:
            if response.is_success:
                return response
            if response.status_code != 429 and response.status_code < 500:
                raise _refusal(service, response, headers)
            problem = f"is busy or out of order (HTTP {response.status_code})"
            wait = _asked_to_wait(response)
        if attempt < _ATTEMPTS:
            backoff = _FIRST_WAIT_S * 2 ** (attempt - 1) * random.uniform(0.8, 1.2)
            time.sleep(min(_LONGEST_WAIT_S, wait if wait is not None else backoff))
    raise SpeechError(f"{service} {problem}, even after {_ATTEMPTS} attempts. Try again later.")


def key_status(service: str, key: str, variable: str, where: str) -> EngineStatus:
    """Status of an engine that only needs a key, and the internet."""
    if is_offline():
        return offline_status(service)
    if key:
        return EngineStatus(available=True)
    return EngineStatus(
        available=False,
        reason=f"No {service} key has been set.",
        fix=f"Get a key at {where} and enter it in the settings, or set {variable}.",
    )


def offline_status(service: str) -> EngineStatus:
    """Status of an engine that is out of reach because Recitara is to stay offline."""
    return EngineStatus(
        available=False,
        reason=f"{service} is reached over the internet, and Recitara is set to stay offline.",
        fix=how_to_go_online(),
    )


def _refusal(service: str, response: httpx.Response, headers: Mapping[str, str]) -> Exception:
    detail = _explanation(response)
    for value in headers.values():
        # Some services repeat a wrong key, and this text ends up in the log.
        if secret := value.removeprefix("Bearer ").strip():
            detail = detail.replace(secret, "[key]")
    detail = detail[:300]
    if response.status_code in (404, 405):
        return NotOfferedError(f"{service} does not offer {response.url.path}. {detail}".strip())
    if response.status_code in (401, 403):
        return EngineUnavailableError(f"{service} did not accept the key. {detail}".strip())
    return SpeechError(f"{service} refused the request (HTTP {response.status_code}). {detail}")


def _explanation(response: httpx.Response) -> str:
    """Dig the human-readable part out of the various shapes of error answers."""
    try:
        body = response.json()
    except ValueError:
        return response.text
    for name in ("error", "detail"):
        if isinstance(body, dict) and name in body:
            body = body[name]
    if isinstance(body, dict):
        body = body.get("message", body)
    return str(body)


def _asked_to_wait(response: httpx.Response) -> float | None:
    try:
        return float(response.headers["retry-after"])
    except (KeyError, ValueError):
        return None
