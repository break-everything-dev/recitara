"""Talking to the test server like the web app does."""

import json

from fastapi.testclient import TestClient
from studio_fakes import BOOK

UPLOAD = {"files": ("The House.txt", BOOK.encode(), "text/plain")}


def finish(client: TestClient, path: str, body: object = None) -> dict:
    """Start a job, watch it to the end, and return its last state."""
    response = client.post(path, json=body)
    assert response.status_code == 202, response.text
    return follow(client, response.json()["id"])[-1]


def follow(client: TestClient, job_id: str) -> list[dict]:
    with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        return [json.loads(x[6:]) for x in stream.iter_lines() if x.startswith("data: ")]
