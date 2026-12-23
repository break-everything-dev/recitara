"""Keeps other people, other programs and websites out.

Everybody on this computer can reach a port on ``127.0.0.1``, and so can every web page the
user visits, which may even give its own domain our address and pass for us (DNS rebinding).
The token keeps all of them out: it is in a file only the user can read. The other checks
are cheap, and still hold should the token ever get into the wrong hands. No web page has any
business here, and browsers cannot help saying who they are.
"""

import hmac
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from recitara.contract.address import CHALLENGE_HEADER, PROOF_HEADER, proof

LOCAL_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})


class Gatekeeper:
    """Checks every request before anything else sees it."""

    def __init__(self, app: ASGIApp, *, token: str) -> None:
        if not token:
            raise ValueError("an empty token would let everybody in")
        self._app = app
        self._token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Let the request pass, or answer it here."""
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
        elif scope["type"] == "http":  # No web sockets here.
            await (self._refusal(Headers(scope=scope)) or self._app)(scope, receive, send)

    def _refusal(self, headers: Headers) -> JSONResponse | None:
        if _hostname(headers.get("host", "")) not in LOCAL_NAMES:
            return _refused(400, "This service only answers to this computer.")
        if "origin" in headers or "sec-fetch-site" in headers:
            return _refused(403, "Requests from web pages are not accepted.")
        offered = headers.get("authorization", "").removeprefix("Bearer ")
        if not hmac.compare_digest(offered.encode(), self._token.encode()):
            refusal = _refused(401, "The token is missing or wrong.")
            if challenge := headers.get(CHALLENGE_HEADER):
                # A client that wants to know whether it is us before it says any more.
                refusal.headers[PROOF_HEADER] = proof(self._token, challenge)
            return refusal
        return None


def _hostname(host: str) -> str | None:
    try:
        return urlsplit(f"//{host}").hostname
    except ValueError:
        return None


def _refused(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail, "kind": "failed"}, status_code=status)
