"""Stops a request that is too large while it is still arriving."""

from fastapi import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MEGABYTE = 1024 * 1024
UPLOAD_LIMIT = 500 * MEGABYTE
_ORDINARY_LIMIT = 25 * MEGABYTE


class BodyLimit:
    """Counts the bytes of a request body as they come in.

    The ``Content-Length`` header is not trusted: it may be missing or wrong.
    """

    def __init__(self, app: ASGIApp, *, upload_limit: int = UPLOAD_LIMIT) -> None:
        self._app = app
        self._upload_limit = upload_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass the request on with a counting ``receive``."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        path = scope["path"].rstrip("/")
        is_upload = path == "/api/projects" or path.endswith("/cast/import")
        limit = self._upload_limit if is_upload else _ORDINARY_LIMIT
        received = 0

        async def counted() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(413, f"That is too large. The limit is {limit // MEGABYTE} MB.")
            return message

        await self._app(scope, counted, send)
