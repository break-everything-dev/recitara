"""A body that never ends must not fill the disk."""

import asyncio

from fastapi import FastAPI, Request

from recitara.server.limits import MEGABYTE, BodyLimit


def test_an_endless_upload_is_cut_off_although_no_length_was_announced() -> None:
    app = FastAPI()

    @app.post("/api/projects")
    async def upload(request: Request) -> int:
        return sum([len(chunk) async for chunk in request.stream()])

    guarded = BodyLimit(app, upload_limit=2 * MEGABYTE)
    sent = 0
    answers: list[dict] = []

    async def receive() -> dict:
        nonlocal sent
        sent += 65536
        assert sent < 10 * MEGABYTE, "the server keeps on reading"
        return {"type": "http.request", "body": b"x" * 65536, "more_body": True}

    async def send(message: dict) -> None:
        answers.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/projects",
        "raw_path": b"/api/projects",
        "query_string": b"",
        "headers": [(b"host", b"localhost"), (b"content-length", b"5")],
        "http_version": "1.1",
        "scheme": "http",
        "server": ("localhost", 80),
        "client": ("localhost", 1),
        "root_path": "",
    }
    asyncio.run(guarded(scope, receive, send))
    assert answers[0]["status"] == 413
