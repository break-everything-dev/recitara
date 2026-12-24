"""The connection to the service, which no other program can take over unnoticed.

Any program on this computer can get the port of a service that has crashed, also in the middle of
our work. So every single connection begins with a question that only somebody who knows the token
can answer; see ``recitara.contract.address``. Until then we say nothing else on it: no request, no
token and no keys.

A socket in the data folder would keep strangers out, too, but not on Windows, and one way that is
right everywhere is easier to keep right than two.
"""

import hmac
import secrets
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import httpcore
import httpx

from recitara.contract.address import CHALLENGE_HEADER, PROOF_HEADER, Address, proof
from recitara.contract.keys import KEYS_HEADER, to_header

_ANSWER_S = 10.0
_LONGEST_WORK_S = 600.0
"""How long one answer may take. Reading a thick PDF or loading a model is not a job."""


def open_line(address: Address, keys: Mapping[str, str] | None = None) -> httpx.Client:
    """Return a way to ask the service. The keys go along with every request."""
    headers = {"Authorization": f"Bearer {address.token}"}
    if keys:
        headers[KEYS_HEADER] = to_header(keys)
    return httpx.Client(
        base_url=address.url,
        headers=headers,
        timeout=httpx.Timeout(_LONGEST_WORK_S, connect=_ANSWER_S),
        transport=_Transport(address),  # And no proxy: it has no business between us and us.
    )


class _Doorkeeper(httpcore.NetworkBackend):
    """Makes connections, and hands out only those that lead to the service."""

    def __init__(self, address: Address) -> None:
        self._address = address
        self._network = httpcore.SyncBackend()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.NetworkStream:
        """Connect. A stranger is the same to us as nobody: ``ConnectError``."""
        stream = self._network.connect_tcp(host, port, timeout, local_address, socket_options)
        try:
            known = self._knows_the_token(stream, timeout)
        except httpcore.TimeoutException as error:
            stream.close()
            raise httpcore.ConnectTimeout(str(error)) from error
        except (httpcore.NetworkError, httpcore.ProtocolError):
            known = False
        except BaseException:
            stream.close()
            raise
        if not known:
            stream.close()
            raise httpcore.ConnectError("another program has got the port of the service")
        return stream

    def _knows_the_token(self, stream: httpcore.NetworkStream, timeout: float | None) -> bool:
        challenge = secrets.token_urlsafe()
        origin = httpcore.URL(self._address.url).origin
        visit = httpcore.HTTP11Connection(origin, stream)
        with visit.stream(
            "GET",
            f"{self._address.url}/api/health",
            headers={"Host": f"127.0.0.1:{self._address.port}", CHALLENGE_HEADER: challenge},
            extensions={"timeout": {"read": timeout, "write": timeout}},
        ) as answer:
            said = {name.lower(): value for name, value in answer.headers}
            wanted = proof(self._address.token, challenge).encode()
            if not hmac.compare_digest(said.get(PROOF_HEADER.lower().encode(), b""), wanted):
                return False
            answer.read()  # Or the next answer on this connection would begin with the rest.
        return bool(visit.is_idle())


class _Transport(httpx.BaseTransport):
    """What ``httpx.HTTPTransport`` does, with a doorkeeper, which that one does not take."""

    def __init__(self, address: Address) -> None:
        self._connections = httpcore.ConnectionPool(
            max_connections=100, keepalive_expiry=5, network_backend=_Doorkeeper(address)
        )

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Send a request over one of the connections."""
        assert isinstance(request.stream, httpx.SyncByteStream)
        with _as_httpx_says_it():
            answer = self._connections.handle_request(
                httpcore.Request(
                    request.method,
                    str(request.url),
                    headers=request.headers.raw,
                    content=request.stream,
                    extensions=request.extensions,
                )
            )
        assert isinstance(answer.stream, Iterable)
        return httpx.Response(
            answer.status,
            headers=answer.headers,
            stream=_Body(answer),
            extensions=answer.extensions,
        )

    def close(self) -> None:
        """Hang up."""
        self._connections.close()


class _Body(httpx.SyncByteStream):
    """The rest of an answer, as it comes in."""

    def __init__(self, answer: httpcore.Response) -> None:
        self._answer = answer

    def __iter__(self) -> Iterator[bytes]:
        with _as_httpx_says_it():
            yield from self._answer.iter_stream()

    def close(self) -> None:
        """Leave the connection to the next request."""
        self._answer.close()


@contextmanager
def _as_httpx_says_it() -> Iterator[None]:
    """Both libraries have the same names for what can go wrong."""
    try:
        yield
    except (httpcore.TimeoutException, httpcore.NetworkError, httpcore.ProtocolError) as error:
        kind = getattr(httpx, type(error).__name__, httpx.TransportError)
        raise kind(str(error)) from error
