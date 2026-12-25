"""The command line as a person and as a script would use it."""

import json
import os
import re
import sys
import threading
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import typer
from served import Served
from studio_fakes import ToneEngine, render_chapter
from typer.testing import CliRunner

from recitara.cli import window
from recitara.cli.main import app
from recitara.cli.session import Session
from recitara.client import Client, ServiceGoneError
from recitara.contract.jobs import Job
from recitara.domain.engine import EngineTier
from recitara.project import ffmpeg

Run = Callable[..., Any]


@pytest.fixture
def make_run(make_studio, make_service, tmp_path: Path, monkeypatch) -> Callable[..., Run]:
    """Run commands next to a service on the same data folder, started when first needed."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setattr(ffmpeg, "missing", lambda: "")

    def make(*engines: ToneEngine, **replaced: object) -> Run:
        served: list[Served] = []

        def reach(start: bool) -> Client:
            if served and served[-1].ended(0):
                served.pop()
            if not served:
                if not start:
                    raise ServiceGoneError("The background service is not running.")
                served.append(make_service(*engines, **replaced))
            return Client(served[-1].line())

        def run(*args: object, stdin: str | None = None) -> Any:
            session = Session(lambda: make_studio(*engines, **replaced), reach)
            return CliRunner().invoke(app, [str(a) for a in args], obj=session, input=stdin)

        return run

    return make


@pytest.fixture
def run(make_run) -> Run:
    return make_run(ToneEngine("tones"), ToneEngine("beeps"))


def ok(result: Any) -> str:
    assert result.exit_code == 0, result.output + result.stderr
    return result.stdout


def _audio(result: Any) -> list[str]:
    names = [Path(file).name for file in json.loads(result.stdout)["files"]]
    return [name for name in names if name.endswith(".mp3")]


# --- In one go ------------------------------------------------------------


def test_make_does_everything_and_sums_it_up(run: Run, book_file: Path, tmp_path: Path) -> None:
    result = run("make", book_file, "--format", "mp3,m4b", "--out", tmp_path / "out")
    assert result.exit_code == 3  # One line of the test book fails its check.
    assert "Checks    11 passed, 0 doubtful, 1 failed, 0 unchecked" in result.stdout
    assert "Duration " in result.stdout
    assert "The House.m4b" in result.stdout
    assert "No language model was used" in result.stderr
    assert "recitara check the-house" in result.stderr
    assert len(list((tmp_path / "out").glob("*.mp3"))) == 3


def test_make_again_goes_on_instead_of_starting_over(make_run, book_file: Path) -> None:
    engine = ToneEngine()
    run = make_run(engine)
    first = run("make", book_file, "--chapters", "1", "--json")
    said = len(engine.said)
    second = run("make", book_file, "--json")
    assert "Going on with the project the-house." in second.stderr
    assert json.loads(first.stdout)["project"] == json.loads(second.stdout)["project"]
    assert _audio(first) == ["01 - The Door.mp3"]
    assert len(_audio(second)) == 3
    assert len(engine.said) == said + 6  # Chapters 2 and 3 only.


def test_make_goes_on_with_a_project_by_its_name(run: Run, book_file: Path) -> None:
    run("new", book_file)
    made = run("make", "the-house", "--json")
    assert "Going on with the project the-house." in made.stderr
    assert len(_audio(made)) == 3
    assert "There is no file" in run("make", "the-horse").stderr


def test_make_applies_the_options_and_keeps_those_of_last_time(run: Run, book_file: Path) -> None:
    run("make", book_file, "--cast", "single", "--style", "plain", "--no-sounds")
    run("make", book_file, "--engine", "beeps")
    settings = json.loads((Path("home/projects/the-house/project.json")).read_text())["settings"]
    assert (settings["cast_mode"], settings["reading_style"]) == ("single_reader", "plain")
    assert (settings["soundscape"]["enabled"], settings["engine"]) == (False, "beeps")


def test_make_reads_again_only_for_another_model(make_run, book_file: Path) -> None:
    from studio_fakes import analyse_book

    readings = []

    def counted(book, model, **options):
        readings.append(model)
        return analyse_book(book, model, **options)

    run = make_run(analyse_book=counted)
    run("make", book_file)
    run("make", book_file)
    run("make", book_file, "--llm", "home:small")
    run("make", book_file, "--llm", "home:small")
    assert [bool(model) for model in readings] == [False, True]


def test_make_from_gutenberg_and_with_the_voices_of_another_book(run: Run, book_file: Path) -> None:
    run("make", book_file)
    result = run("make", "gutenberg:14522", "--cast-from", "the-house", "--chapters", "3")
    assert result.exit_code == 0, result.stderr
    assert "Alice keeps the voice" in result.stdout
    again = run("make", "https://www.gutenberg.org/ebooks/14522", "--chapters", "3")
    assert "Going on with the project pg14522." in again.stderr


def test_make_finds_out_early_that_it_cannot_finish(make_run, book_file: Path, monkeypatch) -> None:
    engine = ToneEngine()
    engine.available = False
    run = make_run(engine)
    result = run("make", book_file)
    assert (result.exit_code, result.stderr) == (1, "Error: No speech engine is installed.\n")
    monkeypatch.setattr(ffmpeg, "missing", lambda: "Install it with: brew install ffmpeg")
    result = run("make", book_file)
    assert (result.exit_code, result.stderr) == (
        1,
        "Error: Install it with: brew install ffmpeg\n",
    )


# --- Step by step ------------------------------------------------------------


def test_the_steps_one_by_one(run: Run, book_file: Path) -> None:
    created = ok(run("new", book_file, "--title", "My House"))
    assert "Created my-house. Next: recitara analyse my-house" in created
    assert "The Window" in created
    assert "Found 3 voices in 3 chapters." in ok(run("analyse", "my-house", "--llm", "home"))
    assert run("render", "my-house", "--chapters", "2-3").exit_code == 0
    assert "Everything was up to date" in ok(run("render", "my-house", "--chapters", "2,3"))
    checked = ok(run("check", "my-house"))
    assert "2. The Window" in checked
    assert "0 failed" in checked
    refused = run("export", "my-house")
    assert (refused.exit_code, refused.stdout) == (1, "")
    assert "1 chapter not recorded yet, starting with “The Door”" in refused.stderr
    assert run("render", "my-house").exit_code == 3
    assert "01 - The Door.flac" in ok(run("export", "my-house", "--format", "flac"))
    listed = json.loads(ok(run("projects", "--json")))
    assert listed[0]["stages"]["exported"]["done"]
    assert "Finished." in ok(run("projects"))


def test_a_folder_of_chapters_is_one_book(run: Run, tmp_path: Path) -> None:
    folder = tmp_path / "Emma"
    folder.mkdir()
    (folder / ".DS_Store").write_bytes(b"x")
    (folder / "notes.rtf").write_bytes(b"x")
    for name in ("one", "two"):
        (folder / f"{name}.txt").write_text(name.title())
    result = run("new", folder)
    assert result.exit_code == 0
    assert "Not books, so not read: Emma/notes.rtf" in result.stderr
    assert ".DS_Store" not in result.stderr


def test_the_check_shows_what_was_heard_instead(run: Run, book_file: Path) -> None:
    run("make", book_file)
    result = run("check", "the-house", "--chapters", "1")
    assert result.exit_code == 3
    failed = next(line for line in result.stdout.splitlines() if "failed  narrator" in line)
    assert "The door creaked." in failed
    assert "only 50% of the words" in failed
    reports = json.loads(run("check", "the-house", "--json").stdout)
    assert len(reports) == 3


def test_the_cast_shows_what_is_documented_and_where(run: Run, book_file: Path) -> None:
    run("new", book_file)
    run("analyse", "the-house")
    shown = ok(run("cast", "show", "the-house"))
    row = next(line for line in shown.splitlines() if "gender" in line)
    assert row.split() == [
        *("gender", "female", "documented", "“said", "Alice”", "(The_House.txt:2)")
    ]
    assert "Voice: 217 Hz" in shown
    only = json.loads(ok(run("cast", "show", "the-house", "--character", "tom", "--json")))
    assert [c["id"] for c in only["characters"]] == ["tom"]
    assert run("cast", "show", "the-house", "--character", "ghost").exit_code == 1


def test_somebody_the_reading_missed_is_added(run: Run, book_file: Path) -> None:
    run("new", book_file)
    run("analyse", "the-house")
    shown = ok(run("script", "show", "the-house", "--chapter", "1", "--ids"))
    line = re.search(r"Only the wind.*\[(c0-\S+)\]", shown)
    assert line is not None
    said = ok(run("cast", "add", "the-house", "Agatha", "--voice", "woman", "--line", line[1]))
    assert "Agatha is in the cast now and says this line." in said
    spoken = ok(run("script", "show", "the-house", "--chapter", "1")).splitlines()
    assert next(row for row in spoken if "Only the wind" in row).startswith("Agatha")
    child = ok(run("cast", "add", "the-house", "Ben", "--voice", "child", "--age", 6, "--json"))
    age = json.loads(child)["design"]["age"]
    assert (age["value"], age["basis"]) == (6, "user")
    assert run("cast", "add", "the-house", "agatha", "--voice", "woman").exit_code == 1
    assert run("cast", "add", "the-house", "Eve", "--voice", "woman", "--line", "7").exit_code == 2


def test_the_script_can_be_read_and_its_sounds_corrected(run: Run, book_file: Path) -> None:
    run("new", book_file)
    run("analyse", "the-house")
    changed = ok(
        run("script", "scene", "the-house", "c0-scene0", "--background", "wind", "--level", "5")
    )
    assert "~ wind at 5% throughout  yours" in changed
    shown = ok(run("script", "show", "the-house", "--chapter", "1"))
    lines = [line.rstrip() for line in shown.splitlines()]
    assert lines[0] == "1. The Door"
    assert "Scene [c0-scene0]  calm" in lines
    spoken = next(line for line in lines if "Who is there?" in line)
    assert spoken.split() == ["Alice", '"Who', "is", 'there?"']
    assert json.loads(ok(run("script", "show", "the-house", "--chapter", "1", "--json")))["scenes"]


def test_a_sound_is_changed_or_removed_by_its_id(run: Run, make_studio, book_file: Path) -> None:
    run("new", book_file)
    run("analyse", "the-house")
    make_studio().sounds.add_cue("the-house", 0, at=30, until=33, sound="owl")
    louder = ok(run("script", "change-sound", "the-house", "c0-own1", "--level", "80"))
    assert "c0-own1 is now owl at 80%" in louder
    assert "~ owl at 80%  [c0-own1]  yours" in ok(
        run("script", "show", "the-house", "--chapter", "1")
    )
    ok(run("script", "remove-sound", "the-house", "c0-own1"))
    assert "owl" not in ok(run("script", "show", "the-house", "--chapter", "1"))
    assert run("script", "remove-sound", "the-house", "c0-own1").exit_code == 1
    assert run("script", "remove-sound", "the-house", "owl").exit_code == 2
    assert run("script", "change-sound", "the-house", "c0-own1").exit_code == 2


def test_doubts_about_the_chapters_are_told_at_once(make_run, book_file: Path) -> None:
    from studio_fakes import load_book

    doubt = "The contents page lists 24 chapters, 22 were found."

    def doubtful(paths, **options):
        return load_book(paths, **options).model_copy(update={"warnings": (doubt,)})

    run = make_run(load_book=doubtful)
    assert f"Note: {doubt}" in run("new", book_file).stderr
    assert f"Note: {doubt}" in run("make", book_file, "--chapter-pattern", "x").stderr


def test_a_mistyped_engine_changes_nothing(run: Run, book_file: Path) -> None:
    run("new", book_file)
    result = run("make", book_file, "--engine", "foo")
    assert result.exit_code == 1
    assert "no speech engine “foo”" in result.stderr
    settings = json.loads(Path("home/projects/the-house/project.json").read_text())["settings"]
    assert settings["engine"] == "auto"


def test_a_cast_goes_from_book_to_book_as_a_file(run: Run, book_file: Path) -> None:
    run("make", book_file)
    assert ok(run("cast", "export", "the-house")).strip() == "the-house.cast.zip"
    run("new", book_file, "--title", "Second")
    imported = ok(run("cast", "import", "second", "the-house.cast.zip"))
    assert "Tom keeps the voice" in imported
    missing = run("cast", "import", "second", "nowhere")
    assert "There is no project “nowhere”" in missing.stderr


def test_gutenberg(run: Run) -> None:
    assert "14522" in ok(run("gutenberg", "search", "canterville", "ghost"))
    assert "Created pg14522" in ok(run("gutenberg", "get", "14522"))


# --- The surroundings ------------------------------------------------------------


def test_engines_can_be_listed_and_tried(run: Run, tmp_path: Path) -> None:
    assert "beeps" in ok(run("engines"))
    assert len(json.loads(ok(run("engines", "list", "--json")))) == 2
    said = ok(run("engines", "test", "tones", "--out", tmp_path / "x.wav"))
    assert "times as fast as speaking" in said
    assert (tmp_path / "x.wav").read_bytes()[:4] == b"RIFF"
    unknown = run("engines", "install", "ghost")
    # Whoever looks early enough sees it start first.
    assert unknown.stderr.endswith("Error: There is no speech engine “ghost”.\n")


def test_a_trial_without_a_place_goes_to_a_new_private_file(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    files = [Path(ok(run("engines", "test", "tones")).splitlines()[-1]) for _ in range(2)]
    assert files[0] != files[1]
    for file in files:
        assert file.parent == tmp_path
        assert file.read_bytes()[:4] == b"RIFF"
        assert os.name == "nt" or file.stat().st_mode & 0o077 == 0


def test_configuration_never_shows_a_key(run: Run) -> None:
    ok(run("config", "set", "llm_provider", "cloud"))
    ok(run("config", "set", "llm_context_tokens", "16000"))
    ok(run("config", "key", "cloud", stdin="sk-secret\n"))
    shown = ok(run("config"))
    assert "sk-secret" not in shown
    assert [line.split() for line in shown.splitlines() if "cloud" in line] == [
        ["llm_provider", "cloud"],
        ["key", "cloud", "set"],
    ]
    assert json.loads(ok(run("config", "--json")))["llm_context_tokens"] == 16000
    ok(run("config", "key", "cloud", "--forget"))
    assert "key cloud             not set" in ok(run("config"))
    assert run("config", "set", "colour", "blue").exit_code == 2
    assert run("config", "set", "llm_context_tokens", "many").exit_code == 2


def test_the_doctor_says_what_to_do(make_run) -> None:
    engine = ToneEngine()
    run = make_run(engine, create_recogniser=lambda name: None)
    healthy = ok(run("doctor"))
    assert "uv sync --extra recommended" in healthy
    engine.available, engine.is_only_a_download_away = False, True
    assert "Tones (the first recording downloads 0 MB)" in ok(run("doctor"))
    assert re.search(r"tones +local +on first use", ok(run("engines")))
    assert "What the others need" not in ok(run("engines"))
    engine.is_only_a_download_away = False
    sick = run("doctor", "--json")
    assert sick.exit_code == 1
    findings = {f["part"]: f["health"] for f in json.loads(sick.stdout)}
    assert (findings["ffmpeg"], findings["Speech engine"]) == ("ok", "problem")


def test_the_doctor_survives_a_broken_part(make_run) -> None:
    def offline(config: object) -> list[str]:
        raise ConnectionError("refused")

    run = make_run(list_models=offline)
    ok(run("config", "set", "llm_provider", "home"))
    result = run("doctor")
    assert result.exit_code == 1
    assert "ConnectionError: refused" in result.stdout
    assert "Disk" in result.stdout


# --- Going wrong ------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "code", "message"),
    [
        (("render", "ghost"), 1, "Error: There is no project “ghost”.\n"),
        (("render", "../ghost"), 1, "Error: There is nothing called “../ghost”.\n"),
        (("new", "nowhere.txt"), 1, "Error: There is no file nowhere.txt.\n"),
        (("make", "x.txt", "--chapters", "3-1"), 2, "not a list of chapters"),
        (("make", "x.txt", "--format", "mp4"), 2, "Known: mp3, m4b"),
        (("make", "x.txt", "--cast", "some"), 2, "full"),
    ],
)
def test_mistakes_end_in_one_line_and_a_status(
    run: Run, args: tuple[str, ...], code: int, message: str
) -> None:
    result = run(*args)
    assert result.exit_code == code
    assert message in result.stderr
    assert "Traceback" not in result.output


def test_bugs_are_owned_up_to(make_run, book_file: Path) -> None:
    def bug(*args: object, **kwargs: object) -> None:
        raise KeyError("oops")

    run = make_run(render_chapter=bug, search_gutenberg=bug)
    run("new", book_file)
    run("analyse", "the-house")
    result = run("render", "the-house")
    assert result.exit_code == 70
    assert "Something went wrong inside Recitara. The log has details under" in result.stderr
    assert "recitara.log" in result.stderr
    here = run("gutenberg", "search", "ghost")
    assert here.exit_code == 70
    assert "inside Recitara (KeyError: 'oops')" in here.stderr
    assert isinstance(run("--debug", "gutenberg", "search", "ghost").exception, KeyError)


# --- In the background ----------------------------------------------------------------------


class Gate:
    """Lets a test hold a recording in the middle."""

    def __init__(self) -> None:
        self.reached = threading.Event()
        self.open = threading.Event()

    def render(self, chapter, *args, progress, **kwargs):
        progress.update("render", 1, 4, "Who is there?")
        self.reached.set()
        while not self.open.wait(0.01):
            progress.update("render", 1, 4, "Who is there?")
        return render_chapter(chapter, *args, progress=progress, **kwargs)


def impatient(monkeypatch, stage: str) -> None:
    """Press Ctrl+C as soon as a job that is followed gets to ``stage``."""
    follow = Client.follow
    pressed = []

    def followed(client: Client, job: str) -> Iterator[Job]:
        for state in follow(client, job):
            yield state
            if state.stage == stage and not pressed:
                pressed.append(True)
                raise KeyboardInterrupt

    monkeypatch.setattr(Client, "follow", followed)


def test_ctrl_c_stops_the_job_and_keeps_what_is_finished(
    make_run, book_file: Path, monkeypatch
) -> None:
    gate = Gate()

    def slow_second_chapter(chapter, *args, **kwargs):
        render = gate.render if chapter.index == 1 else render_chapter
        return render(chapter, *args, **kwargs)

    run = make_run(render_chapter=slow_second_chapter)
    impatient(monkeypatch, "render")
    first = run("make", book_file)
    assert first.exit_code == 130
    assert "Run the same command again" in first.stderr
    assert "stopped" in ok(run("jobs"))
    gate.open.set()
    second = run("make", book_file, "--json")
    assert len(_audio(second)) == 3


def test_a_job_in_the_background_is_seen_watched_and_stopped(
    make_run, book_file: Path, monkeypatch
) -> None:
    gate = Gate()
    run = make_run(render_chapter=gate.render)
    assert "There were no jobs yet." in ok(run("jobs"))
    started = ok(run("make", book_file, "-b"))
    assert "Started making “the-house” in the background." in started
    job = re.search(r"recitara jobs stop (\w+)", started)[1]
    assert gate.reached.wait(60)
    waiting = json.loads(ok(run("export", "the-house", "--background", "--json")))
    assert (waiting["kind"], waiting["state"]) == ("export", "queued")

    listed = ok(run("jobs")).splitlines()
    assert "waiting" in listed[1]
    assert re.search(rf"{job}\s+making “the-house”\s+recording, \d+%", listed[2])
    assert [j["state"] for j in json.loads(ok(run("jobs", "--json")))] == ["queued", "running"]
    unclear = run("jobs", "stop")
    assert unclear.exit_code == 1
    assert "Which one?" in unclear.stderr
    assert "Stopped exporting “the-house”." in ok(run("jobs", "stop", waiting["id"][:6]))

    impatient(monkeypatch, "render")
    watched = run("jobs", "watch")
    assert watched.exit_code == 0
    assert "It goes on in the background." in watched.stderr
    assert run("service", "stop").exit_code == 1
    assert "Stopped making “the-house”. Finished work is kept." in ok(run("jobs", "stop"))
    assert run("jobs", "watch").stderr == "Error: Nothing is running or waiting.\n"
    assert run("jobs", "stop", job).exit_code == 1


def test_watching_to_the_end_shows_what_came_of_it(make_run, book_file: Path) -> None:
    gate = Gate()
    run = make_run(render_chapter=gate.render)
    ok(run("make", book_file, "-b"))
    assert gate.reached.wait(60)
    threading.Timer(0.3, gate.open.set).start()
    watched = run("jobs", "watch")
    assert "Wrote 3 audio files" in ok(watched)
    assert "Recording  Chapter 1 of 3" in watched.stderr
    assert "Wrote 3 audio files" in ok(run("jobs"))


def test_the_service_can_be_seen_and_ended(make_run, book_file: Path) -> None:
    run = make_run()
    assert "Not running." in ok(run("service"))
    assert "It was not running." in ok(run("service", "stop"))
    ok(run("engines", "install", "tones"))
    assert "Nothing to do." in ok(run("service"))
    second = run("service", "run")
    assert (second.exit_code, "It is running already" in second.stderr) == (1, True)
    assert "Stopped." in ok(run("service", "stop"))
    assert "Not running." in ok(run("service"))
    # What was done is still known, although nobody is there to ask.
    assert "installing “tones”" in ok(run("jobs"))


def test_a_change_made_here_reaches_the_running_service(make_run, book_file: Path) -> None:
    given: dict[str, dict[str, str]] = {}
    run = make_run(ToneEngine("beeps", tier=EngineTier.REMOTE), set_speech_keys=given.__setitem__)
    ok(run("engines", "test", "beeps"))
    assert given["beeps"] == {}
    ok(run("config", "key", "beeps", stdin="sk-new\n"))
    given.clear()
    ok(run("engines", "test", "beeps"))
    assert given["beeps"] == {"api_key": "sk-new"}


# --- The window -----------------------------------------------------------------------------


@pytest.fixture
def opened(monkeypatch) -> list[list[str]]:
    """Stand in for the window. Holds what it was opened with."""
    calls: list[list[str]] = []
    module = types.ModuleType("recitara.desktop.main")
    module.main = lambda arguments: calls.append(arguments) or 0
    monkeypatch.setitem(sys.modules, "recitara.desktop.main", module)
    monkeypatch.setattr(window, "find_spec", lambda name: object())
    monkeypatch.setenv("DISPLAY", ":1")
    return calls


def test_without_a_command_the_window_opens(run: Run, opened, book_file: Path) -> None:
    ok(run())
    ok(run("open"))
    ok(run("new", book_file))
    ok(run("open", "the-house"))
    assert opened == [[], [], ["the-house"]]
    assert run("open", "ghost").stderr == "Error: There is no project “ghost”.\n"


def test_without_qt_or_a_display_it_says_what_to_do(run: Run, opened, monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"):
        monkeypatch.delenv(name, raising=False)
    blind = run()
    assert blind.exit_code == 1
    assert "no display" in blind.stderr
    assert "recitara make BOOK" in blind.stderr
    monkeypatch.setattr(window, "find_spec", lambda name: None)
    assert "Install it with: " in run().stderr
    assert opened == []


@pytest.mark.parametrize(
    ("system", "families", "command"),
    [
        ("Darwin", [], "brew install ffmpeg"),
        ("Windows", [], "winget install Gyan.FFmpeg (then open a new terminal)"),
        ("Linux", ["ubuntu", "debian"], "sudo apt install ffmpeg"),
        ("Linux", ["fedora"], "sudo dnf install ffmpeg-free"),
        ("Linux", ["nixos"], ""),
    ],
)
def test_ffmpeg_advice_fits_the_system(system: str, families: list[str], command: str) -> None:
    assert ffmpeg.install_command(system, families) == command


def test_every_command_is_documented() -> None:
    manual = (Path(__file__).parents[2] / "docs" / "cli.md").read_text(encoding="utf-8")
    group = typer.main.get_command(app)
    for name, command in group.commands.items():
        assert f"recitara {name}" in manual
        for inner in getattr(command, "commands", {}):
            assert f"recitara {name} {inner}" in manual or f"… {inner}" in manual or inner == "list"
