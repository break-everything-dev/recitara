"""The client against a real web server: events, versions, errors, coming and going."""

import threading
import time
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from served import PATIENCE_S, TOKEN, Served
from strangers import stranger_at
from studio_fakes import ToneEngine, render_chapter

from recitara.client import Client, ServiceGoneError, ServiceLost
from recitara.contract.errors import (
    BusyError,
    ChangedMeanwhileError,
    InvalidChangeError,
    NotFoundError,
)
from recitara.contract.events import News
from recitara.contract.jobs import JobKind, JobState
from recitara.contract.keys import to_header
from recitara.contract.outcomes import MakeOutcome
from recitara.contract.projects import IngestOptions
from recitara.contract.requests import (
    ChapterPatch,
    CuePatch,
    CueRequest,
    ProjectPatch,
    ScenePatch,
    SegmentPatch,
)
from recitara.domain.engine import EngineTier
from recitara.domain.script import Room
from recitara.domain.settings import AudioFormat, OutputSettings, ProductionSettings
from recitara.project import ffmpeg
from recitara.surroundings import environment

MakeService = Callable[..., Served]


@pytest.fixture(autouse=True)
def with_ffmpeg(monkeypatch) -> None:
    monkeypatch.setattr(ffmpeg, "missing", lambda: "")


@pytest.fixture
def client(make_service: MakeService) -> Client:
    return make_service(ToneEngine("tones"), ToneEngine("beeps", tier=EngineTier.REMOTE)).client


@pytest.fixture
def served(make_service: MakeService) -> Served:
    return make_service(ToneEngine())


class Gate:
    """Lets a test hold a recording in the middle."""

    def __init__(self) -> None:
        self.reached = threading.Event()
        self.open = threading.Event()

    def render(self, chapter, *args, progress, **kwargs):
        progress.update("render", 1, 2, "Who is there?")
        self.reached.set()
        while not self.open.wait(0.01):
            progress.update("render", 1, 2, "Who is there?")
        return render_chapter(chapter, *args, progress=progress, **kwargs)


class Listener:
    """Collects events in a thread, as a window does."""

    def __init__(self, client: Client) -> None:
        self.heard: list[News | ServiceLost] = []
        self._thread = threading.Thread(target=self._listen, args=(client,), daemon=True)
        self._thread.start()

    def _listen(self, client: Client) -> None:
        for event in client.events():
            self.heard.append(event)

    def wait_for(self, fits: Callable[[News | ServiceLost], object]) -> News | ServiceLost:
        deadline = time.monotonic() + PATIENCE_S
        while time.monotonic() < deadline:
            if found := next((event for event in tuple(self.heard) if fits(event)), None):
                return found
            time.sleep(0.01)
        raise AssertionError(f"it was never heard: {self.heard}")

    def ended(self) -> bool:
        self._thread.join(PATIENCE_S)
        return not self._thread.is_alive()


# --- One method for every route -----------------------------------------------------------


def test_a_book_from_beginning_to_end(client: Client, book_file: Path, tmp_path: Path) -> None:
    assert client.health().ffmpeg
    created = client.create_project([book_file], IngestOptions(title="My House"))
    assert (created.project.id, created.known) == ("my-house", False)
    again = client.create_project([book_file], IngestOptions(title="My House"), reuse=True)
    assert (again.project.id, again.known) == ("my-house", True)

    job = client.make("my-house", folder=tmp_path / "out", chapters=[0, 1, 2])
    seen = list(client.follow(job.id))
    assert (job.kind, seen[-1].state) == (JobKind.MAKE, JobState.SUCCEEDED)
    result = seen[-1].result
    assert isinstance(result, MakeOutcome)
    assert result.rendered.checks.failed == 1
    assert Path(result.exported.files[0]).parent == tmp_path / "out"

    assert [p.id for p in client.projects()] == ["my-house"]
    assert client.chapter("my-house", 1).title == "The Window"
    assert Path(client.audio("my-house", 0).path).read_bytes()[:4] == b"fLaC"
    line = client.timeline("my-house", 0)[0].segment_id
    assert client.preview("my-house", 0, line)[:4] == b"RIFF"
    doubtful = next(c for c in client.report("my-house", 0).clips if c.needs_attention)
    accepted = client.accept_line("my-house", 0, doubtful.utterance_id)
    assert not any(clip.needs_attention for clip in accepted.clips)

    wanted = OutputSettings(formats=(AudioFormat.FLAC,))
    assert client.finish(client.export("my-house", output=wanted).id).state is JobState.SUCCEEDED
    assert {file.format for file in client.output("my-house")} == {AudioFormat.FLAC}
    forced = client.finish(client.render("my-house", chapters=[1], force=True).id)
    assert forced.result is not None
    assert forced.result.summary.startswith("Recorded 1 chapter")
    assert [j.kind for j in client.jobs("my-house")] == ["render", "export", "make"]
    client.discard_project("my-house")
    assert client.projects() == []


def test_changes_to_a_project(client: Client, book_file: Path, tmp_path: Path) -> None:
    project = client.create_project([book_file]).project.id
    patch = ProjectPatch(settings=ProductionSettings(engine="beeps"))
    changed = client.update_project(project, patch)
    assert changed.settings.engine == "beeps"
    client.update_project(project, ProjectPatch(settings=ProductionSettings(seed=7)))
    assert client.project(project).settings.engine == "beeps"
    assert client.update_chapter(project, 2, ChapterPatch(excluded=True)).excluded
    assert client.chapters(project)[2].title == "The Roof"
    assert client.omissions(project)
    assert client.set_pronunciations(project, {"Otis": "Oh-tis"}) == client.pronunciations(project)
    image = tmp_path / "cover.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n")
    client.set_cover(project, image)
    assert Path(client.cover(project).path).read_bytes() == image.read_bytes()


def test_cast_and_script(client: Client, book_file: Path, tmp_path: Path) -> None:
    project = client.create_project([book_file]).project.id
    assert client.finish(client.analyse(project, provider="home").id).result is not None
    said = client.audition(project, "tom", text="Good “evening”.")
    assert (said.text, said.wav[:4]) == ("Good “evening”.", b"RIFF")
    before = client.character(project, "tom")
    assert client.recast(project, "tom").value.voices != before.value.voices
    file = client.export_cast(project, tmp_path / "x.cast.zip").path
    second = client.create_project([book_file]).project.id
    assert client.import_cast(second, file).entries
    assert client.import_cast_from(second, project).entries
    merged = client.merge_characters(project, keep="alice", absorb="tom")
    assert [character.id for character in merged.characters] == ["narrator", "alice"]

    script = client.script(project, 0)
    line = script.value.segments[1].id
    given = client.update_segment(
        project, 0, line, SegmentPatch(speaker="narrator"), based_on=script.version
    )
    assert given.value.speaker == "narrator"
    cue = client.add_cue(
        project, 0, CueRequest(at=0, until=1, sound="wind", level=0.2), based_on=given.version
    )
    usual = client.update_cue(project, 0, cue.value.id, CuePatch(level=None))
    assert (usual.value.sound, usual.value.level) == ("wind", None)
    version = client.remove_cue(project, 0, cue.value.id, based_on=usual.version)
    assert version == client.script(project, 0).version
    scene = client.script(project, 0).value.scenes[0].id
    assert client.update_scene(project, 0, scene, ScenePatch(room=Room.CAVE)).value.room == "cave"
    assert client.retake(project, 0, line).value.take > 0
    now = client.script(project, 0)
    assert client.replace_script(project, now.value, based_on=now.version).value.segments


def test_services_and_settings(client: Client) -> None:
    assert {entry.info.id for entry in client.engines()} == {"tones", "beeps"}
    assert client.voices("tones")[0].id == "a"
    assert client.try_engine("tones", "Hello.")[:4] == b"RIFF"
    assert client.finish(client.install_engine("tones").id).state is JobState.SUCCEEDED
    client.remove_engine("tones")
    assert client.update_config({"engine": "tones"}, {"cloud": "sk-1"}).keys["cloud"] == "set"
    config = client.update_config({"llm_model": "x"})
    assert (config.engine, config.llm_model, client.config()) == ("tones", "x", config)
    assert client.providers()[0].configured
    assert client.models("home") == ["small", "smaller"]
    found = client.search_gutenberg("ghost")[0]
    known = client.create_project_from_gutenberg(found.id).project.id
    assert client.create_project_from_gutenberg(found.id, reuse=True).project.id == known
    wind = client.sound("wind", loop=True)
    assert (wind.title, wind.licence, wind.synthetic) == ("Wind – très léger", "CC0", False)
    assert wind.server == "files.test"


# --- Versions and errors --------------------------------------------------------------------


def test_the_slower_of_two_is_told_and_can_go_on(client: Client, book_file: Path) -> None:
    project = client.create_project([book_file]).project.id
    client.finish(client.analyse(project).id)
    read = client.character(project, "alice")
    mine = read.value.model_copy(update={"summary": "Mine"})
    theirs = read.value.model_copy(update={"summary": "Theirs"})
    stored = client.replace_character(project, theirs, based_on=read.version)
    with pytest.raises(ChangedMeanwhileError, match="changed somewhere else"):
        client.replace_character(project, mine, based_on=read.version)
    assert client.replace_character(project, mine, based_on=stored.version).value == mine
    cast = client.cast(project)
    assert client.replace_character(project, theirs, based_on=cast.version).value == theirs
    fresh = client.cast(project)
    assert client.replace_cast(project, fresh.value, based_on=fresh.version).value == fresh.value


def test_errors_are_those_of_the_use_cases(client: Client, book_file: Path) -> None:
    with pytest.raises(NotFoundError, match="There is no project “ghost”"):
        client.project("ghost")
    for odd in ("../ghost", "..", "", "a/b"):
        with pytest.raises(NotFoundError, match="There is nothing called"):
            client.project(odd)
    with pytest.raises(NotFoundError, match="There is no file"):
        client.create_project(["nowhere.txt"])
    project = client.create_project([book_file]).project.id
    with pytest.raises(InvalidChangeError, match="no speech engine “foo”"):
        client.update_project(project, ProjectPatch(settings=ProductionSettings(engine="foo")))
    with pytest.raises(NotFoundError, match="no such job"):
        list(client.follow("ghost"))


# --- Events ---------------------------------------------------------------------------------


def test_everybody_hears_what_anybody_does(make_service: MakeService, book_file: Path) -> None:
    served = make_service(ToneEngine())
    window, terminal = Listener(served.client), Client(served.line())
    first = window.wait_for(lambda e: isinstance(e, News))
    assert isinstance(first, News)
    assert (first.complete, first.jobs, first.projects) == (True, (), {})
    project = terminal.create_project([book_file]).project.id
    changed = window.wait_for(lambda e: isinstance(e, News) and project in e.projects)
    assert isinstance(changed, News)
    assert changed.projects[project] == terminal.project(project).updated_at
    job = terminal.make(project)
    done = window.wait_for(
        lambda e: isinstance(e, News) and any(j.id == job.id and j.finished for j in e.jobs)
    )
    assert isinstance(done, News)
    assert not done.complete
    terminal.discard_project(project)
    window.wait_for(lambda e: isinstance(e, News) and e.projects.get(project, "") is None)


def test_closing_a_client_ends_its_events_at_once(client: Client) -> None:
    window = Listener(client)
    window.wait_for(lambda e: isinstance(e, News))
    began = time.monotonic()
    client.close()
    assert window.ended()
    assert time.monotonic() - began < 10


def test_a_client_can_be_closed_while_it_is_still_connecting(served: Served) -> None:
    # Closing the connection under a thread that reads would leave the thread waiting for ever.
    seen: list[bool] = []
    line = served.line()
    client = Client(line)

    def close_now(_: httpx.Response) -> None:
        client.close()
        seen.append(line.is_closed)

    line.event_hooks = {"response": [close_now]}
    window = Listener(client)
    assert window.ended()
    assert (seen, line.is_closed, window.heard) == ([False], True, [])


def test_an_answer_on_its_way_still_arrives_after_closing(served: Served) -> None:
    line = served.line()
    client = Client(line)
    line.event_hooks = {"response": [lambda _: client.close()]}
    assert client.projects() == []
    assert line.is_closed


def test_a_closed_client_starts_no_other_service(served: Served) -> None:
    started: list[bool] = []

    def find(start: bool) -> httpx.Client:
        started.append(start)
        return served.line()

    client = renewing(find, served)
    client.close()
    with pytest.raises(ServiceGoneError):
        client.projects()
    assert not started


def renewing(find: Callable[[bool], httpx.Client], first: Served) -> Client:
    return Client(first.line(), renew=find)


def test_a_window_finds_the_service_again(make_service: MakeService, book_file: Path) -> None:
    first = make_service(ToneEngine())
    current: list[Served] = []
    asked: list[bool] = []

    def find(start: bool) -> httpx.Client:
        asked.append(start)
        if not current:
            raise ServiceGoneError("The background service is not running.")
        return current[-1].line()

    client = renewing(find, first)
    window = Listener(client)
    window.wait_for(lambda e: isinstance(e, News))
    first.life.end("Somebody said stop.")
    lost = window.wait_for(lambda e: isinstance(e, ServiceLost))
    assert lost == ServiceLost("Somebody said stop.", on_purpose=True)
    assert first.ended()
    time.sleep(1)
    assert asked == [False]  # The events alone do not start what somebody ended.
    with pytest.raises(ServiceGoneError):
        client.projects()
    assert True in asked  # Somebody asking for something does.
    current.append(make_service(ToneEngine()))
    window.heard.clear()
    window.wait_for(lambda e: isinstance(e, News) and e.complete)
    assert client.create_project([book_file]).project.id == "the-house"
    client.close()
    assert window.ended()


def test_who_takes_over_the_port_in_the_middle_hears_neither_token_nor_keys(
    make_service: MakeService,
) -> None:
    keys = {"OPENAI_API_KEY": "sk-around-us"}
    first = make_service(ToneEngine())
    current = [first]
    client = Client(first.line(keys), renew=lambda _: current[-1].line(keys))
    window = Listener(client)
    window.wait_for(lambda e: isinstance(e, News))
    assert client.projects() == []  # So there is a connection to go on with.
    first.stop()
    current.append(make_service(ToneEngine()))
    with stranger_at(first.port) as stranger:
        with pytest.raises(httpx.ConnectError), first.line(keys) as line:
            line.get("/api/projects")
        assert client.update_config({}, {"anthropic": "sk-typed"}).keys["anthropic"] == "set"
        window.heard.clear()
        client.create_project_from_gutenberg(1)
        window.wait_for(lambda e: isinstance(e, News) and e.projects)
        client.close()
    assert stranger.asked == {"GET /api/health"}
    assert not stranger.knows(TOKEN, to_header(keys), "sk-typed")


# --- Work, and the end of it ------------------------------------------------------------------


def test_a_service_nobody_needs_ends(make_service: MakeService, book_file: Path) -> None:
    gate = Gate()
    served = make_service(ToneEngine(), render_chapter=gate.render)
    window = Client(served.line())
    listener = Listener(window)
    listener.wait_for(lambda e: isinstance(e, News))
    served.life._idle_s = 0.5  # Only now: on a slow computer the start alone takes that long.
    assert not served.ended(2)  # Somebody listens.
    project = served.client.create_project([book_file]).project.id
    job = served.client.make(project)
    window.close()
    assert gate.reached.wait(60)
    assert not served.ended(2)  # There is work.
    gate.open.set()
    assert served.ended()
    assert served.runner.get(job.id).state is JobState.SUCCEEDED


def test_quitting_does_not_stop_work_unless_told(
    make_service: MakeService, book_file: Path
) -> None:
    gate = Gate()
    served = make_service(ToneEngine(), render_chapter=gate.render)
    client = served.client
    project = client.create_project([book_file]).project.id
    job = client.make(project)
    assert gate.reached.wait(60)
    with pytest.raises(BusyError, match="Recitara is still making “the-house”"):
        client.quit()
    follower = client.follow(job.id)
    assert next(follower).state is JobState.RUNNING
    client.quit(stop_work=True)
    with pytest.raises(ServiceGoneError, match="finished work is kept"):
        list(follower)
    assert served.ended()
    assert served.runner.get(job.id).interrupted


# --- Keys -----------------------------------------------------------------------------------


@pytest.fixture
def seen(monkeypatch) -> list[str | None]:
    monkeypatch.delenv("RECITARA_OPENAI_API_KEY", raising=False)
    return []


def test_a_job_uses_the_keys_of_whoever_started_it(
    make_service: MakeService, book_file: Path, seen: list[str | None], tmp_path: Path
) -> None:
    gate = Gate()

    def spying(*args, **kwargs):
        seen.append(environment().get("RECITARA_OPENAI_API_KEY"))
        return gate.render(*args, **kwargs)

    served = make_service(ToneEngine(), render_chapter=spying)
    keyed = Client(served.line({"RECITARA_OPENAI_API_KEY": "sk-1"}))
    project = served.client.create_project([book_file]).project.id
    served.client.finish(served.client.analyse(project).id)
    first = keyed.render(project, chapters=[1])
    assert gate.reached.wait(60)
    second = served.client.render(project, chapters=[2])  # Somebody else, without a key.
    gate.open.set()
    served.client.finish(first.id)
    served.client.finish(second.id)
    assert seen == ["sk-1", None]
    # Windows does not let anybody read a lock that is held. There is nothing in it anyway.
    files = (path for path in (tmp_path / "home").rglob("*") if path.is_file())
    written = [path for path in files if path.suffix != ".lock"]
    assert not any(b"sk-1" in path.read_bytes() for path in written)
