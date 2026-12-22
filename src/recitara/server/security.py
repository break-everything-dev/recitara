"""Keeps other websites, other machines and other origins out.

A server on ``localhost`` is reachable from every web page the user visits. A page can
send it requests directly (cross-site request forgery) or give its own domain our address
and pass for us (DNS rebinding). The first shows in the ``Origin`` header, the second in
the ``Host`` header, and neither can be faked by a page.
"""

import hmac
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs, urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

TOKEN_COOKIE = "recitara_token"
LOCAL_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})
_MONTH = 30 * 24 * 3600

_HEADERS = {
    "Content-Security-Policy": "; ".join(
        (
            "default-src 'self'",
            "script-src 'self'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "media-src 'self' blob:",
            "font-src 'self' data:",
            "connect-src 'self'",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        )
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class Gatekeeper:
    """Checks every request before anything else sees it.

    Without a ``token`` only local names are accepted as ``Host``. With one, the server may
    be reached under any name, and the token does the job: a foreign page does not have it.
    """

    def __init__(self, app: ASGIApp, *, token: str | None = None) -> None:
        self._app = app
        self._token = token or None  # An empty token must not mean "everybody".

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Let the request pass, or answer it here."""
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":
            return  # No web sockets here.

        async def send_guarded(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in _HEADERS.items():
                    headers.setdefault(name, value)
            await send(message)

        answer = self._refusal(scope)
        await (answer or self._app)(scope, receive, send_guarded)

    def _refusal(self, scope: Scope) -> Response | None:
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        if self._token is None and _hostname(host) not in LOCAL_NAMES:
            return _refused(400, "This server only answers to localhost.")
        origin = headers.get("origin")
        if origin is not None and urlsplit(origin).netloc != host:
            return _refused(403, "Requests from other websites are not accepted.")
        if scope["path"].startswith("/api") and headers.get("sec-fetch-site") == "cross-site":
            return _refused(403, "Requests from other websites are not accepted.")
        return self._ask_for_token(scope, headers) if self._token else None

    def _ask_for_token(self, scope: Scope, headers: Headers) -> Response | None:
        offered = parse_qs(scope["query_string"].decode("latin-1")).get("token", [""])[0]
        if offered and self._is_token(offered):
            # Out of the address bar and the history, into a cookie scripts cannot read.
            # One slash only: a browser takes “//name” for another server.
            welcome = RedirectResponse("/" + scope["path"].lstrip("/"), status_code=303)
            welcome.set_cookie(TOKEN_COOKIE, offered, max_age=_MONTH, httponly=True, samesite="lax")
            return welcome
        bearer = headers.get("authorization", "").removeprefix("Bearer ")
        if self._is_token(bearer) or self._is_token(_cookie(headers.get("cookie", ""))):
            return None
        return _refused(401, "Open the address with the token that Recitara printed at the start.")

    def _is_token(self, offered: str) -> bool:
        return hmac.compare_digest(offered.encode(), (self._token or "").encode())


def _hostname(host: str) -> str | None:
    try:
        return urlsplit(f"//{host}").hostname
    except ValueError:
        return None


def _cookie(header: str) -> str:
    try:
        morsel = SimpleCookie(header).get(TOKEN_COOKIE)
    except CookieError:
        return ""
    return morsel.value if morsel else ""


def _refused(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)
