"""The HTTP API from the outside: the whole way through, and everything that must not work."""

import json
import re
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from studio_fakes import BOOK, ToneEngine, render_chapter

from recitara.domain.engine import EngineTier
from recitara.domain.settings import PauseSettings
from recitara.project.jobs import JobRunner
from recitara.server.app import create_app

UPLOAD = {"files": ("The House.txt", BOOK.encode(), "text/plain")}


@pytest.fixture
def make_client(make_studio, tmp_path: Path) -> Iterator:
    """Start servers on the same data folder; closing one is stopping it."""
    open_clients: list[TestClient] = []

    def make(*engines: ToneEngine, host: str = "localhost:8000", **options) -> TestClient:
        tools = options.pop("tools", {})
        app = create_app(
            make_studio(*engines, **tools), JobRunner(tmp_path / "home" / "jobs.json"), **options
        )
        client = TestClient(app, base_url=f"http://{host}", raise_server_exceptions=False)
        client.__enter__()
        open_clients.append(client)
        return client

    yield make
    for client in open_clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client(ToneEngine("tones"), ToneEngine("beeps", tier=EngineTier.REMOTE))


def finish(client: TestClient, path: str, body: object = None) -> dict:
    """Start a job, watch it to the end, and return its last state."""
    response = client.post(path, json=body)
    assert response.status_code == 202, response.text
    return follow(client, response.json()["id"])[-1]


def follow(client: TestClient, job_id: str) -> list[dict]:
    with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        return [json.loads(x[6:]) for x in stream.iter_lines() if x.startswith("data: ")]


@pytest.fixture
def project(client: TestClient) -> str:
    created = client.post("/api/projects", files=UPLOAD)
    assert created.status_code == 201, created.text
    path = f"/api/projects/{created.json()['id']}"
    assert finish(client, f"{path}/analyse", {"provider": "home"})["state"] == "succeeded"
    return path


@pytest.fixture
def rendered(client: TestClient, project: str) -> str:
    assert finish(client, f"{project}/render")["state"] == "succeeded"
    return project


# --- The whole way ------------------------------------------------------------------------


def test_from_upload_to_download(client: TestClient) -> None:
    created = client.post("/api/projects", files=UPLOAD).json()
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
    assert chapters[0]["checks"] == {"passed": 5, "warnings": 0, "failed": 1, "skipped": 0}
    timeline = client.get(f"{path}/timeline/0").json()
    assert timeline[0]["segment_id"] == "c0-p0-s1"
    report = client.get(f"{path}/reports/0").json()
    assert report["recogniser"] == "ears"

    assert finish(client, f"{path}/export", {"formats": ["mp3", "m4b"]})["state"] == "succeeded"
    files = client.get(f"{path}/output").json()
    assert [(f["format"], f["chapter"]) for f in files] == [
        ("mp3", 0),
        ("mp3", 1),
        ("mp3", 2),
        ("m4b", None),
    ]
    download = client.get(f"{path}/output/{files[0]['name']}")
    assert len(download.content) == files[0]["size"]
    assert "attachment" in download.headers["content-disposition"]
    summary = client.get("/api/projects").json()[0]
    assert (summary["words"], summary["stages"]["exported"]["done"]) == (39, True)


def test_players_can_jump(client: TestClient, rendered: str) -> None:
    whole = client.get(f"{rendered}/audio/0")
    assert whole.headers["accept-ranges"] == "bytes"
    part = client.get(f"{rendered}/audio/0", headers={"Range": "bytes=100-199"})
    assert part.status_code == 206
    assert part.content == whole.content[100:200]
    assert part.headers["content-range"] == f"bytes 100-199/{len(whole.content)}"
    beyond = client.get(f"{rendered}/audio/0", headers={"Range": "bytes=99999999-"})
    assert beyond.status_code == 416


def test_folders_arrive_with_their_structure_and_without_clutter(client: TestClient) -> None:
    names = ["Emma/ch10.txt", "Emma/ch2.txt", "Emma/cover.jpg", "Emma/.DS_Store"]
    files = [("files", (Path(n).name, f"Part {n}".encode())) for n in names]
    created = client.post("/api/projects", files=files, data={"relative_paths": names})
    assert created.status_code == 201, created.text
    assert created.json()["source_files"] == ["Emma/ch10.txt", "Emma/ch2.txt"]
    assert created.json()["passed_over"] == ["Emma/cover.jpg"]


def test_a_loose_chapter_in_a_strange_format_is_not_dropped(client: TestClient) -> None:
    files = [("files", ("ch1.txt", b"One")), ("files", ("ch2.rtf", b"Two"))]
    refused = client.post("/api/projects", files=files)
    assert refused.status_code == 422
    assert "“ch2.rtf” is not a book Recitara can read." in refused.json()["detail"]


def test_options_travel_as_json(client: TestClient) -> None:
    data = {"options": json.dumps({"title": "Another Name"})}
    assert client.post("/api/projects", files=UPLOAD, data=data).json()["id"] == "another-name"
    wrong = client.post("/api/projects", files=UPLOAD, data={"options": '{"titel": "x"}'})
    assert wrong.status_code == 422
    assert "titel" in wrong.json()["detail"]


def test_gutenberg(client: TestClient) -> None:
    found = client.get("/api/gutenberg/search", params={"q": "ghost"}).json()
    created = client.post("/api/projects/from-gutenberg", json={"ebook_id": found[0]["id"]})
    assert created.status_code == 201
    assert created.json()["metadata"]["source_url"].endswith("/ebooks/14522")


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


def test_a_cast_travels_as_a_file(client: TestClient, project: str) -> None:
    exported = client.get(f"{project}/cast/export")
    assert 'filename="the-house.cast.zip"' in exported.headers["content-disposition"]
    second = client.post("/api/projects", files=UPLOAD).json()["id"]
    path = f"/api/projects/{second}/cast/import"
    report = client.post(path, files={"file": ("x.cast.zip", exported.content)}).json()
    assert {e["action"] for e in report["entries"]} == {"reused"}
    damaged = client.post(path, files={"file": ("x.cast.zip", b"no zip")})
    assert (damaged.status_code, damaged.json()["detail"]) == (400, "This is not a cast file.")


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


def test_covers(client: TestClient, project: str) -> None:
    assert client.get(f"{project}/cover").status_code == 404
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 10
    assert client.put(f"{project}/cover", files={"file": ("c.png", png)}).status_code == 204
    assert client.get(f"{project}/cover").content == png
    svg = client.put(f"{project}/cover", files={"file": ("c.png", b"<svg onload=x>")})
    assert svg.status_code == 422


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
    providers = {p["id"]: p for p in client.get("/api/llm/providers").json()}
    assert (providers["cloud"]["configured"], providers["home"]["configured"]) == (False, True)
    assert client.get("/api/llm/providers/home/models").json() == ["small", "smaller"]
    sound = client.get("/api/sounds/preview", params={"description": "wind", "loop": True})
    assert sound.content[:4] == b"RIFF"
    assert sound.headers["x-sound-licence"] == "CC0"
    assert sound.headers["x-sound-title"] == "Wind%20%E2%80%93%20tr%C3%A8s%20l%C3%A9ger"
    nothing = client.get("/api/sounds/preview", params={"description": "nothing"})
    assert nothing.status_code == 404


def test_keys_can_be_written_but_not_read(client: TestClient) -> None:
    before = client.get("/api/config").json()
    assert before["keys"] == {"beeps": "", "cloud": ""}
    before["keys"]["cloud"] = "sk-secret"
    before["llm_provider"] = "cloud"
    stored = client.put("/api/config", json=before)
    assert stored.json()["keys"] == {"beeps": "", "cloud": "set"}
    assert client.put("/api/config", json=stored.json()).json() == stored.json()
    assert client.get("/api/llm/providers").json()[0]["configured"]
    assert client.put("/api/config", json={"llm_model": "x"}).json()["llm_provider"] == "cloud"
    for path in ("/api/config", "/api/llm/providers", "/api/engines"):
        assert "sk-secret" not in client.get(path).text
    unknown = client.put("/api/config", json={"llm_provider": "ghost"})
    assert "Choose from: cloud, home, none" in unknown.json()["detail"]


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


def test_cancel_and_go_on_later(make_client) -> None:
    gate = Gate()
    client = make_client(tools={"render_chapter": gate.render})
    path = f"/api/projects/{client.post('/api/projects', files=UPLOAD).json()['id']}"
    finish(client, f"{path}/analyse")
    job = client.post(f"{path}/render").json()
    assert gate.reached.wait(5)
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


def test_after_a_restart_the_job_can_be_started_again(make_client) -> None:
    gate = Gate()
    first = make_client(tools={"render_chapter": gate.render})
    path = f"/api/projects/{first.post('/api/projects', files=UPLOAD).json()['id']}"
    finish(first, f"{path}/analyse")
    job = first.post(f"{path}/render").json()
    assert gate.reached.wait(5)
    first.__exit__(None, None, None)

    second = make_client()
    lost = second.get("/api/jobs", params={"subject": "the-house"}).json()[0]
    assert (lost["id"], lost["state"], lost["interrupted"]) == (job["id"], "failed", True)
    assert finish(second, f"{path}/render")["state"] == "succeeded"


def test_a_finished_job_is_not_streamed_for_ever(client: TestClient, project: str) -> None:
    job = client.get("/api/jobs").json()[0]
    assert [e["state"] for e in follow(client, job["id"])] == ["succeeded"]
    again = client.get(f"/api/jobs/{job['id']}/events", headers={"Last-Event-ID": "succeeded"})
    assert again.status_code == 204
    assert client.get("/api/jobs/ghost/events").status_code == 404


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


@pytest.mark.parametrize(
    "name",
    [
        "../project.json",
        "..%2Fproject.json",
        "%2e%2e/project.json",
        "..%5Cproject.json",
        "%2Fetc%2Fpasswd",
        "credits.txt",
        ".x.mp3",
    ],
)
def test_downloads_stay_in_the_output_folder(client: TestClient, rendered: str, name: str) -> None:
    finish(client, f"{rendered}/export")
    response = client.get(f"{rendered}/output/{name}")
    assert response.status_code == 404
    assert "schema_version" not in response.text


@pytest.mark.parametrize("project_id", ["..", "%2e%2e", "..%2F..", "%2Fetc", "a%00b", "A"])
def test_project_ids_stay_in_the_projects_folder(client: TestClient, project_id: str) -> None:
    assert client.get(f"/api/projects/{project_id}/chapters").status_code == 404


def test_uploads_cannot_escape(client: TestClient, tmp_path: Path) -> None:
    for name in ("../../evil.txt", "/tmp/evil.txt", "C:\\evil.txt"):
        refused = client.post("/api/projects", files=UPLOAD, data={"relative_paths": [name]})
        assert refused.status_code == 422
    assert not list(tmp_path.rglob("evil.txt"))
    assert client.get("/api/projects").json() == []


@pytest.mark.parametrize(
    ("name", "content"), [("virus.exe", b"MZ"), ("bad.txt", b"unreadable"), ("noname", b"x")]
)
def test_unusable_uploads_leave_no_trace(
    client: TestClient, tmp_path: Path, name: str, content: bytes
) -> None:
    refused = client.post("/api/projects", files={"files": (name, content)})
    assert 400 <= refused.status_code < 500
    assert refused.json()["detail"].endswith((".", "?"))
    assert [p for p in (tmp_path / "home" / "projects").iterdir() if p.is_dir()] == []


def test_uploads_have_a_limit(make_client) -> None:
    client = make_client(upload_limit=2 * 1024 * 1024)
    big = client.post("/api/projects", files={"files": ("big.txt", b"x" * (3 * 1024 * 1024))})
    assert big.status_code == 413
    assert big.json()["detail"] == "That is too large. The limit is 2 MB."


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
        {"Origin": "http://localhost:9999"},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
def test_other_websites_cannot_send_requests(client: TestClient, headers: dict) -> None:
    refused = client.post("/api/projects", files=UPLOAD, headers=headers)
    assert refused.status_code == 403
    assert client.get("/api/projects").json() == []
    own = client.get("/api/projects", headers={"Origin": "http://localhost:8000"})
    assert own.status_code == 200


def test_other_machines_need_the_token(make_client) -> None:
    client = make_client(host="192.168.1.20:8000", token="letmein")
    assert client.get("/api/projects").status_code == 401
    assert client.get("/").status_code == 401
    assert client.get("/", params={"token": "wrong"}).status_code == 401
    bearer = {"Authorization": "Bearer letmein"}
    assert client.get("/api/projects", headers=bearer).status_code == 200
    welcome = client.get("/", params={"token": "letmein"}, follow_redirects=False)
    assert (welcome.status_code, welcome.headers["location"]) == (303, "/")
    assert "HttpOnly" in welcome.headers["set-cookie"]
    assert client.get("/api/projects").status_code == 200  # The cookie is enough now.
    astray = client.get(
        "http://192.168.1.20:8000//evil.example?token=letmein", follow_redirects=False
    )
    assert astray.headers["location"] == "/evil.example"
    stolen = client.post("/api/projects", headers={"Origin": "http://evil.example"})
    assert stolen.status_code == 403


def test_an_empty_token_does_not_open_the_door(make_client) -> None:
    client = make_client(host="192.168.1.20:8000", token="")
    assert client.get("/api/projects").status_code == 400


def test_every_answer_carries_the_protective_headers(client: TestClient) -> None:
    for path in ("/", "/api/projects", "/api/ghost", "/api/projects/ghost"):
        headers = client.get(path).headers
        assert "script-src 'self'" in headers["content-security-policy"]
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"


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


# --- The web app --------------------------------------------------------------------------------


def test_a_page_explains_that_the_web_app_is_not_built(make_client, tmp_path: Path) -> None:
    client = make_client(static_dir=tmp_path / "nowhere")
    assert "npm run build" in client.get("/").text


def test_the_web_app_finds_its_own_way(make_client, tmp_path: Path) -> None:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<title>app</title>")
    (static / "assets" / "app-1a2b.js").write_text("let x")
    (tmp_path / "private.txt").write_text("private")
    client = make_client(static_dir=static)
    assert client.get("/projects/emma/cast").text == "<title>app</title>"
    asset = client.get("/assets/app-1a2b.js")
    assert "immutable" in asset.headers["cache-control"]
    assert asset.headers["content-type"].startswith("text/javascript")
    assert client.get("/assets/old.js").status_code == 404
    for sneaky in ("/..%2Fprivate.txt", "/%2e%2e/private.txt", "/assets/..%2F..%2Fprivate.txt"):
        assert "private" not in client.get(sneaky).text


# --- The description ------------------------------------------------------------------------------


def test_the_api_description_is_fit_for_generating_types(client: TestClient) -> None:
    document = client.get("/openapi.json").json()
    operations = [o for path in document["paths"].values() for o in path.values()]
    ids = [o["operationId"] for o in operations]
    assert len(set(ids)) == len(ids)
    schemas = document["components"]["schemas"]
    assert set(schemas["Cast"]["required"]) == set(schemas["Cast"]["properties"])
    assert "required" not in schemas["AnalyseRequest"]
    vague = [name for name, schema in schemas.items() if not schema and name != "JsonValue"]
    assert vague == []


def test_the_documented_routes_are_the_real_ones(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    offered = {(m.upper(), _normal(path)) for path, ops in paths.items() for m in ops}
    planned, further = _documented("architecture.md"), _documented("api.md")
    assert len(planned) > 35
    assert planned - offered == set()
    assert offered - planned - further == set()


def _documented(name: str) -> set[tuple[str, str]]:
    """Read ``METHOD /path`` from the tables; '…' stands for the project's address."""
    found = set()
    text = (Path(__file__).parents[2] / "docs" / name).read_text(encoding="utf-8")
    for method, path in re.findall(r"`(GET|PUT|POST|PATCH|DELETE) ([^`?]+)[^`]*`", text):
        found.add((method, _normal(path.replace("…", "/api/projects/{id}"))))
    return found


def _normal(path: str) -> str:
    return "/".join("{}" if part.startswith("{") else part for part in path.split("/"))
