"""Editing through the API: sounds, second windows, answers by hand."""

import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from http_helpers import finish, follow
from pydantic import BaseModel
from studio_fakes import ToneEngine, analyse_book, render_chapter

from recitara.llm.relay import RelayModel
from recitara.project import ffmpeg

CAST_ALICE = "cast/alice"


# --- Sounds --------------------------------------------------


def test_sounds_can_be_added_changed_and_removed_for_good(client: TestClient, project: str) -> None:
    script = f"{project}/script/0"
    place = {"at": 10, "until": 14}
    first = client.post(f"{script}/cues", json={**place, "sound": "door creaking"})
    assert first.status_code == 201
    cue = first.json()
    assert (cue["basis"], cue["level"]) == ("user", None)
    second = client.post(f"{script}/cues", json={"at": 0, "until": 0, "sound": "wind"}).json()
    louder = client.patch(f"{script}/cues/{cue['id']}", json={"level": 0.8}).json()
    assert (louder["sound"], louder["level"]) == ("door creaking", 0.8)
    usual = client.patch(f"{script}/cues/{cue['id']}", json={"level": None}).json()
    assert usual["level"] is None
    assert client.delete(f"{script}/cues/{second['id']}").status_code == 204
    finish(client, f"{project}/analyse")
    stored = client.get(script).json()
    assert [c["id"] for c in stored["cues"]] == [cue["id"]]
    assert stored["sounds_edited"]


@pytest.mark.parametrize(
    "bad",
    [
        {"at": 5, "until": 4, "sound": "x"},
        {"at": 0, "until": 99999, "sound": "x"},
        {"at": 0, "until": 1, "sound": "  "},
        {"at": 0, "until": 1, "sound": "x", "level": 2},
    ],
)
def test_impossible_sounds_are_refused(client: TestClient, project: str, bad: dict) -> None:
    assert client.post(f"{project}/script/0/cues", json=bad).status_code == 422
    assert client.delete(f"{project}/script/0/cues/ghost").status_code == 404


def test_a_scene_gets_another_place_and_background(client: TestClient, project: str) -> None:
    scene = f"{project}/script/0/scenes/c0-scene0"
    changed = client.patch(scene, json={"room": "cave", "ambience": [{"sound": "drips"}]})
    assert changed.status_code == 200, changed.text
    assert (changed.json()["room"], changed.json()["mood"]) == ("cave", "calm")
    assert changed.json()["ambience"][0]["basis"] == "user"
    finish(client, f"{project}/analyse")
    kept = client.get(f"{project}/script/0").json()["scenes"][0]
    assert (kept["room"], kept["ambience"][0]["sound"]) == ("cave", "drips")
    silent = client.patch(scene, json={"ambience": []}).json()
    assert silent["ambience"] == []


# --- Lines that sound fine --------------------------------------------------


def test_an_accepted_line_stops_asking_for_attention(client: TestClient, rendered: str) -> None:
    report = client.get(f"{rendered}/reports/0").json()
    line = next(c for c in report["clips"] if c["transcript"]["verdict"] == "fail")
    accept = {"utterance_id": line["utterance_id"], "accepted": True}
    accepted = client.post(f"{rendered}/reports/0/accept", json=accept).json()
    assert [c["accepted"] for c in accepted["clips"]].count(True) == 1
    checks = client.get(f"{rendered}/chapters").json()[0]["checks"]
    assert (checks["failed"], checks["accepted"], checks["passed"]) == (0, 1, 5)
    again = finish(client, f"{rendered}/render", {"chapters": [0], "force": True})
    assert again["result"]["warnings"] == []
    # Another voice makes it another take, which nobody has listened to.
    client.post(f"{rendered}/cast/narrator/recast")
    other = finish(client, f"{rendered}/render", {"chapters": [0]})
    assert "1 line" in other["result"]["warnings"][0]
    unknown = {"utterance_id": "ghost", "accepted": True}
    assert client.post(f"{rendered}/reports/0/accept", json=unknown).status_code == 404


# --- Casts and files --------------------------------------------------


def test_voices_come_from_another_book_in_the_library(
    client: TestClient, project: str, book: dict
) -> None:
    second = client.post("/api/projects", json=book).json()["project"]["id"]
    path = f"/api/projects/{second}/cast/import-from"
    report = client.post(path, json={"project_id": "the-house"}).json()
    assert {e["action"] for e in report["entries"]} == {"reused"}
    assert client.post(path, json={"project_id": "ghost"}).status_code == 404


# --- Two windows --------------------------------------------------


def test_the_slower_of_two_windows_is_told(client: TestClient, project: str) -> None:
    path = f"{project}/{CAST_ALICE}"
    first = client.get(path)
    whole = client.get(f"{project}/cast")
    entry = {**first.json(), "summary": "From window A"}
    match = {"If-Match": first.headers["etag"]}
    stored = client.put(path, json=entry, headers=match)
    assert stored.status_code == 200
    late = client.put(path, json={**first.json(), "summary": "From window B"}, headers=match)
    assert late.status_code == 412
    assert "changed somewhere else in the meantime" in late.json()["detail"]
    stale_cast = {"If-Match": whole.headers["etag"]}
    assert client.put(path, json=entry, headers=stale_cast).status_code == 412
    fresh = {"If-Match": stored.headers["etag"]}
    assert client.put(path, json=entry, headers=fresh).status_code == 200
    now = {"If-Match": client.get(f"{project}/cast").headers["etag"]}
    assert client.put(path, json=entry, headers=now).status_code == 200
    assert client.put(path, json=entry).status_code == 200


def test_every_change_to_a_script_continues_from_the_last(client: TestClient, project: str) -> None:
    script = f"{project}/script/0"
    tag = client.get(script).headers["etag"]
    line = client.get(script).json()["segments"][1]["id"]
    changed = client.patch(
        f"{script}/segments/{line}", json={"speaker": "tom"}, headers={"If-Match": tag}
    )
    cue = {"at": 0, "until": 1, "sound": "wind"}
    refused = client.post(f"{script}/cues", json=cue, headers={"If-Match": tag})
    assert refused.status_code == 412
    next_tag = {"If-Match": changed.headers["etag"]}
    assert client.post(f"{script}/cues", json=cue, headers=next_tag).status_code == 201


# --- A new description, a new voice --------------------------------------------------


def test_a_new_description_is_heard_at_once(client: TestClient, project: str) -> None:
    alice = client.get(f"{project}/{CAST_ALICE}").json()
    edited = {**alice, "design": {**alice["design"], "age": {**alice["design"]["age"], "value": 9}}}
    stored = client.put(f"{project}/{CAST_ALICE}", json=edited).json()
    assert stored["voices"]["tones"] != alice["voices"]["tones"]
    assert not stored["voice_locked"]
    assert client.put(f"{project}/{CAST_ALICE}", json=stored).json() == stored
    locked = client.put(f"{project}/{CAST_ALICE}", json={**stored, "voice_locked": True}).json()
    locked["design"]["age"]["value"] = 80
    assert client.put(f"{project}/{CAST_ALICE}", json=locked).json()["voices"] == stored["voices"]


# --- By hand --------------------------------------------------


class People(BaseModel):
    """The one thing the test analysis asks."""

    names: list[str]


@pytest.fixture
def by_hand(make_client, tmp_path: Path, book: dict) -> TestClient:
    """A server whose analysis asks one question through the real relay model."""
    folder = tmp_path / "relay"

    def ask(book, model, *, progress, **options):
        def nap(_: float) -> None:
            progress.update("characters", 0, 1, "Waiting for you")
            time.sleep(0.01)

        relay = RelayModel(folder, "", 8000, timeout_s=1e6, sleep=nap)
        question = f"Who is in {book.metadata.title}?"
        if model is not None:
            relay.complete(system="Read.", prompt=question, schema=People)
        return analyse_book(book, model, progress=progress, **options)

    client = make_client(ToneEngine("tones"), tools={"analyse_book": ask})
    settings = {"llm_provider": "relay", "llm_base_url": str(folder)}
    assert client.patch("/api/config", json=settings).status_code == 200
    client.post("/api/projects", json=book)
    return client


def wait_for(client: TestClient, job_id: str, fits: Callable[[dict], object]) -> dict:
    for _ in range(300):
        job = client.get(f"/api/jobs/{job_id}").json()
        if fits(job):
            return job
        time.sleep(0.02)
    raise AssertionError(f"it never happened: {job}")


def test_a_question_is_answered_inside_the_app(by_hand: TestClient) -> None:
    job = by_hand.post("/api/projects/the-house/analyse").json()["id"]
    question = wait_for(by_hand, job, lambda j: j["question"])["question"]
    assert "Who is in The House?" in question["text"]
    assert question["answer_file"].endswith(".answer.json")
    by_hand.post(f"/api/jobs/{job}/answer", json={"text": "Alice, I think."})
    again = wait_for(by_hand, job, lambda j: j["question"] and j["question"]["refusals"])
    again = again["question"]
    assert (again["number"], again["text"]) == (question["number"], question["text"])
    assert "It is not complete" in again["refused"]
    assert "no complete JSON object" in again["complaint"], "for the chat"
    same = by_hand.post(f"/api/jobs/{job}/answer", json={"text": "Alice, I think."})
    assert same.status_code == 422
    assert "the same answer as before" in same.json()["detail"]
    by_hand.post(f"/api/jobs/{job}/answer", json={"text": '{"names": ["Alice"]}'})
    done = follow(by_hand, job)[-1]
    assert (done["state"], done["question"]) == ("succeeded", None)
    late = by_hand.post(f"/api/jobs/{job}/answer", json={"text": "{}"})
    assert late.status_code == 409


def test_nothing_queues_behind_a_question_and_stop_stops_it(
    by_hand: TestClient, book: dict
) -> None:
    job = by_hand.post("/api/projects/the-house/analyse").json()["id"]
    wait_for(by_hand, job, lambda j: j["question"])
    other = by_hand.post("/api/projects", json=book).json()["project"]["id"]
    path = f"/api/projects/{other}"
    assert finish(by_hand, f"{path}/analyse", {"provider": "none"})["state"] == "succeeded"
    second = by_hand.post(f"{path}/analyse").json()
    assert second["state"] == "queued"
    assert second["message"] == "Waits until the questions about “the-house” are answered."
    began = time.monotonic()
    by_hand.delete(f"/api/jobs/{job}")
    assert follow(by_hand, job)[-1]["state"] == "cancelled"
    assert time.monotonic() - began < 2
    by_hand.delete(f"/api/jobs/{second['id']}")


# --- Two books at once --------------------------------------------------


@pytest.mark.parametrize("way", ["export", "make"])
def test_finished_files_do_not_wait_for_the_recording_of_another_book(
    make_client, book: dict, monkeypatch, way: str
) -> None:
    monkeypatch.setattr(ffmpeg, "missing", lambda: "")
    begun, go_on = threading.Event(), threading.Event()
    slow: list[str] = []

    def record(chapter, *args, **kwargs):
        if slow:
            begun.set()
            go_on.wait(60)
        return render_chapter(chapter, *args, **kwargs)

    client = make_client(ToneEngine("tones"), tools={"render_chapter": record})
    ids = [client.post("/api/projects", json=book).json()["project"]["id"] for _ in range(2)]
    ready, long = (f"/api/projects/{name}" for name in ids)
    for path in (ready, long):
        finish(client, f"{path}/analyse", {"provider": "none"})
    finish(client, f"{ready}/render")
    slow.append("from now on")
    recording = client.post(f"{long}/render").json()["id"]
    assert begun.wait(60)
    own = client.post(f"{long}/export").json()
    assert own["message"] == f"Waits until recording “{ids[1]}” is finished."
    done = finish(client, f"{ready}/{way}")
    assert done["state"] == "succeeded", done["error"]
    assert client.get(f"{ready}/output").json()
    assert client.get(f"/api/jobs/{recording}").json()["state"] == "running"
    if way == "make":
        # With a line changed there is something to record, and that has to wait.
        line = client.get(f"{ready}/script/0").json()["segments"][1]["id"]
        client.patch(f"{ready}/script/0/segments/{line}", json={"speaker": "narrator"})
        waits = client.post(f"{ready}/make").json()
        assert waits["message"] == f"Waits until recording “{ids[1]}” is finished."
    go_on.set()
    assert follow(client, own["id"])[-1]["state"] == "succeeded"
