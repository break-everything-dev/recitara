"""The HTTP API from the outside: the whole way through, and everything that must not work."""

import re
import threading
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from http_helpers import finish, follow
from studio_fakes import render_chapter

from recitara.domain.settings import PauseSettings
from recitara.project import ffmpeg
from recitara.service.security import Gatekeeper

# --- The whole way ------------------------------------------------------------------------


def test_from_a_file_to_finished_files(client: TestClient, book: dict) -> None:
    created = client.post("/api/projects", json=book).json()["project"]
    assert (created["id"], created["metadata"]["title"]) == ("the-house", "The House")
    path = f"/api/projects/{created['id']}"
    assert not created["stages"]["analysed"]["done"]

    analysed = finish(client, f"{path}/analyse")
    assert "No language model" in analysed["result"]["warnings"][0]
    assert [c["id"] for c in client.get(f"{path}/cast").json()["characters"]] == [
        "narrator",
        "alice",
        "tom",
    ]
    done = finish(client, f"{path}/render", {"chapters": [0, 1, 2]})
    assert (done["stage"], done["done"]) == ("render", done["total"])
    assert done["result"]["summary"].startswith("Recorded 3 chapters")

    chapters = client.get(f"{path}/chapters").json()
    assert [c["has_audio"] for c in chapters] == [True] * 3
    assert chapters[0]["checks"] == {
        "passed": 5,
        "warnings": 0,
        "failed": 1,
        "accepted": 0,
        "skipped": 0,
    }
    timeline = client.get(f"{path}/timeline/0").json()
    assert timeline[0]["segment_id"] == "c0-p0-s1"
    report = client.get(f"{path}/reports/0").json()
    assert report["recogniser"] == "ears"

    assert (
        finish(client, f"{path}/export", {"output": {"formats": ["mp3", "m4b"]}})["state"]
        == "succeeded"
    )
    files = client.get(f"{path}/output").json()
    assert [(f["format"], f["chapter"]) for f in files] == [
        ("mp3", 0),
        ("mp3", 1),
        ("mp3", 2),
        ("m4b", None),
    ]
    assert Path(files[0]["path"]).stat().st_size == files[0]["size"]
    summary = client.get("/api/projects").json()[0]
    assert (summary["words"], summary["stages"]["exported"]["done"]) == (39, True)


def test_a_recording_is_a_file_on_this_computer(client: TestClient, rendered: str) -> None:
    first = client.get(f"{rendered}/audio/0").json()
    assert Path(first["path"]).read_bytes()[:4] == b"fLaC"
    finish(client, f"{rendered}/render", {"chapters": [0], "force": True})
    assert client.get(f"{rendered}/audio/0").json()["changed_at"] > first["changed_at"]
    assert client.get(f"{rendered}/audio/9").status_code == 404


def test_a_folder_is_one_book_without_the_clutter(client: TestClient, tmp_path: Path) -> None:
    folder = tmp_path / "Emma"
    folder.mkdir()
    for name in ("ch10.txt", "ch2.txt", "cover.jpg", ".DS_Store"):
        (folder / name).write_text(f"Part {name}")
    created = client.post("/api/projects", json={"paths": [str(folder)]})
    assert created.status_code == 201, created.text
    assert created.json()["project"]["source_files"] == ["Emma/ch10.txt", "Emma/ch2.txt"]
    assert created.json()["project"]["passed_over"] == ["Emma/cover.jpg"]


def test_the_same_files_lead_to_the_same_project_if_wanted(client: TestClient, book: dict) -> None:
    first = client.post("/api/projects", json=book).json()
    again = client.post("/api/projects", json={**book, "reuse": True})
    assert (again.status_code, again.json()["known"]) == (200, True)
    assert again.json()["project"]["id"] == first["project"]["id"]
    another = client.post("/api/projects", json=book)
    assert (another.status_code, another.json()["project"]["id"]) == (201, "the-house-2")


def test_options_travel_along(client: TestClient, book: dict) -> None:
    named = client.post("/api/projects", json={**book, "options": {"title": "Another Name"}})
    assert named.json()["project"]["id"] == "another-name"
    wrong = client.post("/api/projects", json={**book, "options": {"titel": "x"}})
    assert wrong.status_code == 422
    assert "titel" in wrong.json()["detail"]


def test_gutenberg(client: TestClient) -> None:
    found = client.get("/api/gutenberg/search", params={"q": "ghost"}).json()
    created = client.post("/api/projects/from-gutenberg", json={"ebook_id": found[0]["id"]})
    assert created.status_code == 201
    assert created.json()["project"]["metadata"]["source_url"].endswith("/ebooks/14522")


def test_editing_the_cast(client: TestClient, project: str) -> None:
    tom = client.get(f"{project}/cast").json()["characters"][2]
    tom["summary"] = "A calm man."
    assert client.put(f"{project}/cast/tom", json=tom).json()["summary"] == "A calm man."
    mismatch = client.put(f"{project}/cast/alice", json=tom)
    assert mismatch.status_code == 422
    recast = client.post(f"{project}/cast/tom/recast").json()
    assert recast["voices"]["tones"] != tom["voices"]["tones"]
    audition = client.post(f"{project}/cast/tom/audition", json={"text": "Good evening."})
    assert audition.headers["content-type"] == "audio/wav"
    assert audition.content[:4] == b"RIFF"
    assert audition.headers["x-recitara-text"] == "Good%20evening."
    assert client.post(f"{project}/cast/tom/audition").status_code == 200
    merged = client.post(f"{project}/cast/merge", json={"keep": "alice", "absorb": "tom"})
    assert [c["id"] for c in merged.json()["characters"]] == ["narrator", "alice"]


def test_a_cast_travels_as_a_file(
    client: TestClient, project: str, book: dict, tmp_path: Path
) -> None:
    file = tmp_path / "x.cast.zip"
    exported = client.post(f"{project}/cast/export", json={"path": str(file)})
    assert exported.json()["path"] == str(file)
    second = client.post("/api/projects", json=book).json()["project"]["id"]
    path = f"/api/projects/{second}/cast/import"
    report = client.post(path, json={"path": str(file)}).json()
    assert {e["action"] for e in report["entries"]} == {"reused"}
    file.write_bytes(b"no zip")
    damaged = client.post(path, json={"path": str(file)})
    assert (damaged.status_code, damaged.json()["detail"]) == (400, "This is not a cast file.")
    assert client.post(path, json={"path": str(tmp_path / "no.zip")}).status_code == 404
    assert client.post(path, json={"path": book["paths"][0]}).status_code == 422


def test_editing_the_script(client: TestClient, project: str) -> None:
    script = client.get(f"{project}/script/0").json()
    line = script["segments"][1]["id"]
    patched = client.patch(f"{project}/script/0/segments/{line}", json={"speaker": "tom"})
    assert (patched.json()["speaker"], patched.json()["speaker_basis"]) == ("tom", "user")
    assert client.post(f"{project}/script/0/segments/{line}/preview").content[:4] == b"RIFF"
    del script["segments"][1]
    refused = client.put(f"{project}/script/0", json=script)
    assert refused.status_code == 422
    assert "word for word" in refused.json()["detail"]
    assert client.put(f"{project}/script/1", json=script).status_code == 422


def test_patching_settings_keeps_the_rest(client: TestClient, project: str) -> None:
    body = {"settings": {"engine": "beeps", "pauses": {"sentence": 0.1}}}
    changed = client.patch(project, json=body).json()
    assert changed["engine"] == "beeps"
    assert changed["settings"]["pauses"]["paragraph"] == PauseSettings().paragraph
    assert client.patch(project, json={"settings": {"engin": "x"}}).status_code == 422


def test_covers(client: TestClient, project: str, tmp_path: Path) -> None:
    assert client.get(f"{project}/cover").status_code == 404
    image = tmp_path / "c.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 10)
    assert client.put(f"{project}/cover", json={"path": str(image)}).status_code == 204
    stored = Path(client.get(f"{project}/cover").json()["path"])
    assert (stored.name, stored.read_bytes()) == ("cover.png", image.read_bytes())
    image.write_bytes(b"<svg onload=x>")
    assert client.put(f"{project}/cover", json={"path": str(image)}).status_code == 422
    assert client.put(f"{project}/cover", json={"path": str(tmp_path)}).status_code == 404


def test_pronunciations_and_chapter_labels(client: TestClient, project: str) -> None:
    entries = {"entries": {"Otis": "Oh-tis"}}
    assert client.put(f"{project}/pronunciations", json=entries).json() == entries
    assert client.get(f"{project}/pronunciations").json() == entries
    info = client.patch(f"{project}/chapters/2", json={"title": "Up", "excluded": True}).json()
    assert (info["title"], info["excluded"]) == ("Up", True)
    assert client.get(f"{project}/omissions").json()[-1]["reason"] == "excluded_by_user"


def test_services(client: TestClient) -> None:
    assert client.get("/api/health").json()["version"]
    assert client.get("/api/engines").json()[0]["status"]["available"]
    assert client.get("/api/engines/tones/voices").json()[0]["id"] == "a"
    assert client.get("/api/engines/ghost/voices").status_code == 404
    assert client.post("/api/engines/ghost/install").status_code == 202
    assert client.delete("/api/engines/ghost/install").status_code == 404
    assert client.delete("/api/engines/tones/install").status_code == 204
    said = client.post("/api/engines/tones/try", json={"text": "Hello."})
    assert said.content[:4] == b"RIFF"
    providers = {p["id"]: p for p in client.get("/api/llm/providers").json()}
    assert (providers["cloud"]["configured"], providers["home"]["configured"]) == (False, True)
    assert client.get("/api/llm/providers/home/models").json() == ["small", "smaller"]
    sound = client.get("/api/sounds/preview", params={"description": "wind", "loop": True})
    assert sound.content[:4] == b"RIFF"
    assert sound.headers["x-sound-licence"] == "CC0"
    assert sound.headers["x-sound-server"] == "files.test"
    assert sound.headers["x-sound-title"] == "Wind%20%E2%80%93%20tr%C3%A8s%20l%C3%A9ger"
    nothing = client.get("/api/sounds/preview", params={"description": "nothing"})
    assert nothing.status_code == 404


def test_keys_can_be_written_but_not_read(client: TestClient) -> None:
    before = client.get("/api/config").json()
    assert before["keys"] == {"beeps": "", "cloud": ""}
    before["keys"]["cloud"] = "sk-secret"
    before["llm_provider"] = "cloud"
    stored = client.patch("/api/config", json=before)
    assert stored.json()["keys"] == {"beeps": "", "cloud": "set"}
    assert client.patch("/api/config", json=stored.json()).json() == stored.json()
    assert client.get("/api/llm/providers").json()[0]["configured"]
    assert client.patch("/api/config", json={"llm_model": "x"}).json()["llm_provider"] == "cloud"
    for path in ("/api/config", "/api/llm/providers", "/api/engines"):
        assert "sk-secret" not in client.get(path).text
    unknown = client.patch("/api/config", json={"llm_provider": "ghost"})
    assert "Choose from: cloud, home, none, relay" in unknown.json()["detail"]


# --- Jobs -------------------------------------------------------------------------------------


class Gate:
    """Lets a test hold a recording in the middle."""

    def __init__(self) -> None:
        self.reached = threading.Event()
        self.open = threading.Event()

    def render(self, chapter, *args, progress, **kwargs):
        progress.update("render", 1, 2, "Who · is there?")
        self.reached.set()
        while not self.open.wait(0.01):
            progress.update("render", 1, 2, "Who · is there?")
        return render_chapter(chapter, *args, progress=progress, **kwargs)


def test_cancel_and_go_on_later(make_client, book: dict) -> None:
    gate = Gate()
    client = make_client(tools={"render_chapter": gate.render})
    path = f"/api/projects/{client.post('/api/projects', json=book).json()['project']['id']}"
    finish(client, f"{path}/analyse")
    job = client.post(f"{path}/render").json()
    assert gate.reached.wait(60)
    assert client.delete(path).status_code == 409
    running = client.get(f"/api/jobs/{job['id']}").json()
    assert (running["chapter"], running["line"]) == (0, "Who · is there?")
    assert running["message"] == "Chapter 1 of 3 · The Door · Who · is there?"
    assert running["started_at"] >= running["created_at"]
    client.delete(f"/api/jobs/{job['id']}")
    assert follow(client, job["id"])[-1]["state"] == "cancelled"
    gate.open.set()
    assert finish(client, f"{path}/render")["state"] == "succeeded"
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_after_a_restart_the_job_can_be_started_again(make_client, book: dict) -> None:
    gate = Gate()
    first = make_client(tools={"render_chapter": gate.render})
    path = f"/api/projects/{first.post('/api/projects', json=book).json()['project']['id']}"
    finish(first, f"{path}/analyse")
    job = first.post(f"{path}/render").json()
    assert gate.reached.wait(60)
    first.__exit__(None, None, None)

    second = make_client()
    lost = second.get("/api/jobs", params={"subject": "the-house"}).json()[0]
    assert (lost["id"], lost["state"], lost["interrupted"]) == (job["id"], "failed", True)
    assert finish(second, f"{path}/render")["state"] == "succeeded"


def test_a_finished_job_is_not_streamed_for_ever(client: TestClient, project: str) -> None:
    job = client.get("/api/jobs").json()[0]
    assert [e["state"] for e in follow(client, job["id"])] == ["succeeded"]
    assert client.get("/api/jobs/ghost/events").status_code == 404


def test_one_job_goes_the_whole_way(
    client: TestClient, book: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(ffmpeg, "missing", lambda: "")
    path = f"/api/projects/{client.post('/api/projects', json=book).json()['project']['id']}"
    out = tmp_path / "Audiobooks"
    done = finish(client, f"{path}/make", {"folder": str(out), "chapters": [1, 2]})
    assert (done["state"], done["step"]["number"], done["step"]["of"]) == ("succeeded", 3, 3)
    result = done["result"]
    assert "No language model" in result["warnings"][0]
    assert result["rendered"]["recorded"] == [1, 2]
    assert {Path(file).parent for file in result["exported"]["files"]} == {out}
    again = finish(client, f"{path}/make", {"chapters": [1, 2]})
    assert (again["result"]["analysed"], again["step"]["of"]) == (None, 1)
    assert again["result"]["rendered"]["unchanged"] == [1, 2]
    afresh = finish(client, f"{path}/make", {"chapters": [2], "force": True})
    assert afresh["result"]["rendered"]["recorded"] == [2]
    # Two chapters have no files: nobody has asked for them.
    assert client.get(path).json()["stages"]["exported"]["pending"] == [0, 1]
    relative = client.post(f"{path}/make", json={"folder": "Audiobooks"})
    assert relative.status_code == 422


def test_making_is_refused_at_once_if_it_could_not_end_well(
    client: TestClient, project: str, monkeypatch
) -> None:
    monkeypatch.setattr(ffmpeg, "missing", lambda: "Install ffmpeg first.")
    refused = client.post(f"{project}/make")
    assert (refused.status_code, refused.json()["kind"]) == (409, "not_ready")


def test_simultaneous_edits_of_different_lines_all_arrive(client: TestClient, project: str) -> None:
    lines = [s["id"] for s in client.get(f"{project}/script/0").json()["segments"]]

    def give_to_tom(line: str) -> None:
        client.patch(f"{project}/script/0/segments/{line}", json={"speaker": "tom"})

    threads = [threading.Thread(target=give_to_tom, args=(line,)) for line in lines]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    speakers = {s["speaker"] for s in client.get(f"{project}/script/0").json()["segments"]}
    assert speakers == {"tom"}


# --- What must not work ---------------------------------------------------------------------


@pytest.mark.parametrize("project_id", ["..", "%2e%2e", "..%2F..", "%2Fetc", "a%00b", "A"])
def test_project_ids_stay_in_the_projects_folder(client: TestClient, project_id: str) -> None:
    assert client.get(f"/api/projects/{project_id}/chapters").status_code == 404


@pytest.mark.parametrize(
    ("name", "content"), [("virus.exe", b"MZ"), ("bad.txt", b"unreadable"), ("noname", b"x")]
)
def test_unusable_files_leave_no_trace(
    client: TestClient, tmp_path: Path, name: str, content: bytes
) -> None:
    (tmp_path / name).write_bytes(content)
    refused = client.post("/api/projects", json={"paths": [str(tmp_path / name)]})
    assert 400 <= refused.status_code < 500
    assert refused.json()["detail"].endswith((".", "?"))
    home = tmp_path / "home" / "projects"
    assert not home.exists() or [p for p in home.iterdir() if p.is_dir()] == []
    relative = client.post("/api/projects", json={"paths": [name]})
    assert (relative.status_code, relative.json()["kind"]) == (422, "invalid")


@pytest.mark.parametrize(
    "host", ["evil.example", "evil.example:8000", "localhost.evil.example", "127.0.0.1.nip.io", ""]
)
def test_dns_rebinding_is_stopped_by_the_host_header(client: TestClient, host: str) -> None:
    for path in ("/api/projects", "/", "/openapi.json"):
        assert client.get(path, headers={"Host": host}).status_code == 400


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1:1234", "[::1]:8000", "LOCALHOST:80"])
def test_local_names_are_welcome(client: TestClient, host: str) -> None:
    assert client.get("/api/health", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Origin": "http://localhost:8000"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "none"},
    ],
)
def test_no_web_page_can_send_requests(client: TestClient, book: dict, headers: dict) -> None:
    refused = client.post("/api/projects", json=book, headers=headers)
    assert refused.status_code == 403
    assert client.get("/api/projects").json() == []


@pytest.mark.parametrize("given", ["", "Bearer", "Bearer wrong", "Bearer ünsinn", "letmein2"])
def test_nobody_gets_in_without_the_token(client: TestClient, given: str) -> None:
    for path in ("/api/health", "/api/projects", "/api/nothing", "/openapi.json"):
        refused = client.get(path, headers={"Authorization": given.encode()})
        assert refused.status_code == 401
    in_address = client.get("/api/health?token=letmein", headers={"Authorization": ""})
    assert in_address.status_code == 401


def test_an_empty_token_is_not_accepted(make_studio, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="everybody"):
        Gatekeeper(FastAPI(), token="")


def test_every_failure_is_a_sentence(make_client) -> None:
    def bug(query: str) -> list:
        raise ZeroDivisionError("internal detail")

    client = make_client(tools={"search_gutenberg": bug})
    crash = client.get("/api/gutenberg/search", params={"q": "ghost"})
    assert crash.status_code == 500
    assert "went wrong inside Recitara" in crash.json()["detail"]
    assert "internal detail" not in crash.text
    for response in (
        client.get("/api/gutenberg/search", params={"q": ""}),
        client.get("/api/nothing/here"),
        client.get("/api/projects/ghost"),
        client.post("/api/projects/from-gutenberg", json={"ebook_id": "x"}),
        client.request("PATCH", "/api/health"),
    ):
        assert 400 <= response.status_code < 500
        assert isinstance(response.json()["detail"], str)


# --- The description ------------------------------------------------------------------------------


def test_the_documented_routes_are_the_real_ones(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    offered = {(m.upper(), _normal(path)) for path, ops in paths.items() for m in ops}
    assert _documented("architecture.md") == offered
    assert _documented("api.md") - offered == set()


def _documented(name: str) -> set[tuple[str, str]]:
    """Read ``METHOD /path`` from the tables; '…' stands for the project's address."""
    found = set()
    text = (Path(__file__).parents[2] / "docs" / name).read_text(encoding="utf-8")
    for method, path in re.findall(r"`(GET|PUT|POST|PATCH|DELETE) ([^`?]+)[^`]*`", text):
        found.add((method, _normal(path.replace("…", "/api/projects/{id}"))))
    return found


def _normal(path: str) -> str:
    return "/".join("{}" if part.startswith("{") else part for part in path.split("/"))
