"""The settings of a book by name, on the command line."""

import json
import re
from pathlib import Path

import pytest
from studio_fakes import ToneEngine
from terminal import Run, complaint, ok

from recitara.domain.engine import EngineTier


@pytest.fixture
def house(run: Run, book_file: Path) -> str:
    """A book that is recorded and exported."""
    assert run("make", book_file).exit_code == 3
    return "the-house"


def values(run: Run, book: str) -> dict[str, object]:
    return {s["name"]: s["value"] for s in json.loads(ok(run("settings", book, "--json")))}


def test_every_setting_is_shown_with_what_it_does(run: Run, house: str) -> None:
    shown = ok(run("settings", house))
    row = next(line for line in shown.splitlines() if line.startswith("pauses.sentence"))
    assert row.split()[:5] == ["pauses.sentence", "0.6", "Silence", "between", "two"]
    assert "Takes a number from 0 to 5 seconds." in shown
    one = ok(run("settings", house, "validation.enabled"))
    assert "Takes on or off." in one
    assert "pauses" not in one
    assert ok(run("settings", house, "soundscape")).count("Takes") == 4


def test_a_change_is_kept_and_its_price_is_told(run: Run, house: str) -> None:
    said = ok(run("settings", house, "variation", "0.5"))
    assert "variation is 0.5 now. It was 1.\n" in said
    assert "3 chapters have to be recorded again. Next: recitara make the-house\n" in said
    assert "default: 1" in ok(run("settings", house))
    assert "that is how it is already" in ok(run("settings", house, "variation", "0.5"))
    back = ok(run("settings", house, "--reset", "variation"))
    assert back == "variation is 1 now. It was 0.5.\n"


def test_a_value_may_begin_with_a_minus(run: Run, house: str) -> None:
    said = ok(run("settings", house, "output.loudness_lufs", "-16"))
    assert "3 chapters have to be put together again, which takes seconds" in said
    assert values(run, house)["output.loudness_lufs"] == -16
    assert run("settings", house, "--colour").exit_code == 2


def test_several_change_at_once_and_a_group_goes_back(run: Run, house: str) -> None:
    ok(run("settings", house, "--set", "pauses.sentence=1", "--set", "pauses.paragraph=2"))
    now = values(run, house)
    assert (now["pauses.sentence"], now["pauses.paragraph"]) == (1, 2)
    back = ok(run("settings", house, "--reset", "pauses")).splitlines()
    assert [line.split()[0] for line in back] == ["pauses.sentence", "pauses.paragraph"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("pauses.sentence", "long"), "It takes a number from 0 to 5 seconds."),
        (("pause.sentence", "1"), "Did you mean pauses.sentence?"),
        (("--reset", "language"), "Set it by its name"),
        (("--reset", "pause.sentence"), "Did you mean pauses.sentence?"),
        (("--set", "language"), "not of the form NAME=VALUE"),
    ],
)
def test_what_does_not_fit_changes_nothing(
    run: Run, house: str, args: tuple[str, ...], message: str
) -> None:
    before = values(run, house)
    assert message in complaint(run("settings", house, *args))
    assert values(run, house) == before


def test_the_steps_take_settings_by_name(run: Run, book_file: Path) -> None:
    ok(run("new", book_file, "--set", "seed=3", "--set", "engine=beeps"))
    run("analyse", "the-house")
    run("render", "the-house", "--set", "pauses.sentence=1")
    run("export", "the-house", "--set", "output.bitrate_kbps=64")
    run("make", "the-house", "--no-sounds", "--set", "soundscape.bed_level=10%")
    now = values(run, "the-house")
    assert (now["seed"], now["engine"], now["pauses.sentence"]) == (3, "beeps", 1)
    assert (now["output.bitrate_kbps"], now["soundscape.bed_level"]) == (64, 0.1)
    assert now["soundscape.enabled"] is False


def test_nothing_is_created_with_a_setting_that_does_not_exist(run: Run, book_file: Path) -> None:
    assert run("new", book_file, "--set", "engine=foo").exit_code == 1
    assert run("new", book_file, "--set", "colour=red").exit_code == 2
    assert run("make", book_file, "--set", "seed=red").exit_code == 2
    assert json.loads(ok(run("projects", "--json"))) == []


# --- Without checking --------------------------------------------------------------------


def test_a_book_is_made_without_checking(make_run, book_file: Path) -> None:
    asked = []
    run = make_run(create_recogniser=lambda name: asked.append(name))
    ok(run("make", book_file, "--set", "validation.enabled=off"))
    assert asked == []
    unchecked = run("check", "the-house")
    assert "0 failed, 4 unchecked" in ok(unchecked)
    assert "Checking is switched off for this book" in unchecked.stderr
    again = run("settings", "the-house", "validation.enabled", "on")
    assert "3 chapters have to be gone through again; the recordings are kept." in ok(again)


# --- The defaults ------------------------------------------------------------------------


def test_the_defaults_say_what_they_do_and_take(run: Run) -> None:
    shown = ok(run("config"))
    assert "Takes none, ollama, anthropic" in shown
    ok(run("config", "set", "allow_sound_download", "no"))
    assert re.search(r"allow_sound_download +off +Whether recordings", ok(run("config")))
    refused = run("config", "set", "allow_sound_download", "maybe")
    assert "It takes on or off." in complaint(refused)


def test_the_model_of_a_speech_server_of_ones_own_is_a_default(make_run) -> None:
    given: dict[str, dict[str, str]] = {}
    server = ToneEngine("openai-compatible", tier=EngineTier.REMOTE)
    run = make_run(server, set_speech_keys=given.__setitem__)
    ok(run("config", "set", "speech_base_url", "http://localhost:8880/v1"))
    ok(run("config", "set", "speech_model", "kokoro"))
    ok(run("engines", "test", "openai-compatible"))
    assert given["openai-compatible"] == {
        "base_url": "http://localhost:8880/v1",
        "model": "kokoro",
    }


# --- The language -------------------------------------------------------------------------


@pytest.fixture
def bilingual(make_run) -> Run:
    return make_run(ToneEngine("english"), ToneEngine("german", languages=("de",)))


def test_another_language_brings_an_engine_that_reads_it(bilingual: Run, book_file: Path) -> None:
    run = bilingual
    run("make", book_file)
    said = ok(run("settings", "the-house", "language", "German"))
    assert "language is de now. It was en." in said
    assert "3 chapters have to be recorded again." in said
    run("render", "the-house")
    detail = json.loads(ok(run("projects", "--json")))[0]
    assert detail["stages"]["rendered"]["stale"] is False
    record = json.loads(Path("home/projects/the-house/audio/ch-001.json").read_text())
    assert record["engine"] == "german"
    book = json.loads(Path("home/projects/the-house/book.json").read_text("utf-8"))
    assert book["metadata"]["language"] == "de", "the finished files name it, too"


def test_an_engine_that_cannot_read_the_language_is_told_at_once(
    bilingual: Run, book_file: Path
) -> None:
    run = bilingual
    run("make", book_file, "--set", "engine=english")
    result = run("settings", "the-house", "language", "de-at")
    assert "language is de-AT now" in ok(result)
    assert "3 chapters have to be recorded again." in result.stdout
    assert "Note: english cannot read this language." in result.stderr
    assert "Next:" not in result.stdout, "nothing can be made as it is"
    helped = run("settings", "the-house", "engine", "german")
    assert ok(helped) == "engine is german now. It was english.\n"
    assert "cannot read" not in helped.stderr
    assert "not a language we know" in run("settings", "the-house", "language", "Elvish").stderr
