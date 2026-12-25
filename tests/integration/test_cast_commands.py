"""Who is in the book and how they sound, corrected on the command line."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from terminal import Run, complaint, ok


@pytest.fixture
def house(run: Run, book_file: Path) -> str:
    """A book that is recorded."""
    ok(run("new", book_file))
    ok(run("analyse", "the-house"))
    run("render", "the-house")
    return "the-house"


@pytest.fixture
def who(run: Run, house: str) -> Callable[[str], dict[str, Any]]:
    """Return a character as the service has them."""

    def look(character: str) -> dict[str, Any]:
        shown = ok(run("cast", "show", house, "--character", character, "--json"))
        return json.loads(shown)["characters"][0]

    return look


# --- Who somebody is -----------------------------------------------------------------------


def test_names_and_the_size_of_a_part_are_corrected(run: Run, house: str, who) -> None:
    said = ok(
        run("cast", "rename", house, "tom", "--name", "Thomas", "--also", "Tom", "--part", "main")
    )
    assert said == "Thomas, also Tom: main part.\n", "nobody can hear that"
    ok(run("cast", "rename", house, "Tom", "--also", "Tommy", "--also", "Mr. Tom"))
    tom = who("tom")
    assert (tom["name"], tom["aliases"], tom["role"]) == ("Thomas", ["Tommy", "Mr. Tom"], "main")
    ok(run("cast", "rename", house, "mr tom", "--also", ""))
    assert who("tom")["aliases"] == []
    assert "recitara cast teller" in complaint(
        run("cast", "rename", house, "tom", "--part", "narrator")
    )
    assert run("cast", "rename", house, "tom").exit_code == 2


def test_a_mistyped_name_is_answered_with_a_better_one(run: Run, house: str) -> None:
    refused = run("cast", "lock", house, "Alise")
    assert refused.stderr == (
        "Error: There is no character “Alise” in the cast. Did you mean alice?\n"
    )


def test_two_entries_become_one_person(run: Run, house: str) -> None:
    said = ok(run("cast", "merge", house, "Tom", "Alice"))
    assert said.startswith("Tom and Alice are one person now, with 3 lines.\n1 chapter has to be")
    assert "Next: recitara render the-house" in said
    cast = json.loads(ok(run("cast", "show", house, "--json")))
    assert [c["id"] for c in cast["characters"]] == ["narrator", "alice"]
    spoken = ok(run("script", house, "--chapter", "1"))
    assert next(line for line in spoken.splitlines() if "Only the wind" in line).startswith("Alice")
    assert run("cast", "merge", house, "alice", "alice").exit_code == 1


def test_a_character_tells_the_story(run: Run, house: str) -> None:
    said = ok(run("cast", "teller", house, "alice"))
    assert said.startswith("Alice tells the story now.\n3 chapters have to be recorded again.")
    assert "tells the story" in ok(run("cast", house))
    back = ok(run("cast", "teller", house, "narrator"))
    assert back == "The story is told in a voice of its own now.\n", "everything fits again"


# --- How they sound -------------------------------------------------------------------------


def test_a_voice_is_heard_with_words_and_a_manner(run: Run, house: str) -> None:
    heard = run("cast", "hear", house, "alice", "--text", "Good evening.", "--manner", "whisper")
    assert ok(heard).strip() == "alice.wav"
    assert "Alice says: Good evening." in heard.stderr
    assert Path("alice.wav").read_bytes()[:4] == b"RIFF"
    own = run("cast", "hear", house, "Tom", "--out", "own.wav")
    assert "Only the wind" in own.stderr
    assert Path("own.wav").exists()
    assert "Known are: plain, whisper" in complaint(
        run("cast", "hear", house, "tom", "--manner", "sung")
    )


def test_a_changed_description_finds_another_voice(run: Run, house: str, who) -> None:
    said = ok(
        run("cast", "voice", house, "tom", "--age", 70, "--pitch", "-0.3", "--timbre", "warm,dark")
    )
    assert "Voice of Tom: 242 Hz. A new voice was chosen to fit the description." in said
    assert "1 chapter has to be recorded again. Next: recitara render the-house" in said
    design = who("tom")["design"]
    assert (design["age"]["value"], design["age"]["basis"]) == (70, "user")
    assert (design["pitch"]["value"], design["timbre"]["value"]) == (-0.3, ["warm", "dark"])
    ok(run("cast", "voice", house, "tom", "--timbre", "", "--description", "An old man."))
    design = who("tom")["design"]
    assert (design["timbre"]["value"], design["description"]) == ([], "An old man.")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((), "Say what to change"),
        (("--age", 200), "less than or equal to 95"),
        (("--timbre", "shiny"), "Up to 3 of these: warm"),
        (("--timbre", "warm,dark,thin,soft"), "Up to 3 of these: warm"),
    ],
)
def test_a_voice_that_nobody_has_is_refused(
    run: Run, house: str, args: tuple[object, ...], message: str
) -> None:
    assert message in complaint(run("cast", "voice", house, "tom", *args))


def test_a_locked_voice_stays_whatever_is_said_about_it(run: Run, house: str, who) -> None:
    before = who("alice")["voices"]
    assert "The voice of Alice is locked." in ok(run("cast", "lock", house, "alice"))
    changed = run("cast", "voice", house, "alice", "--age", 70)
    assert ok(changed) == "Voice of Alice: 217 Hz.\n"
    assert "recitara cast unlock the-house alice" in changed.stderr
    assert who("alice")["voices"] == before
    assert "Unlock it" in run("cast", "recast", house, "alice").stderr
    ok(run("cast", "unlock", house, "alice"))
    assert "Voice of Alice: " in ok(run("cast", "recast", house, "alice"))
    assert who("alice")["voices"] != before


def test_a_voice_stays_behind_or_comes_along_to_the_next_book(run: Run, house: str, who) -> None:
    assert "will get a new voice" in ok(run("cast", "reuse", house, "tom", "--no"))
    assert who("tom")["reuse_voice"] is False
    assert "will have the same voice" in ok(run("cast", "reuse", house, "tom"))
    assert who("tom")["reuse_voice"] is True


# --- A voice that changes in the course of the book ------------------------------------------


def test_a_voice_changes_later_in_the_book(run: Run, house: str, who) -> None:
    added = run("cast", "add-stretch", house, "alice", "--chapter", 2, "--name", "Years later")
    assert "Stretch 1, “Years later”, begins with chapter 2, paragraph 1." in ok(added)
    assert "recitara cast voice the-house alice --stretch 1" in added.stderr
    assert "cannot mix its voices" in added.stderr
    said = ok(run("cast", "voice", house, "alice", "--stretch", 1, "--age", 70))
    assert "Voice of Alice: 242 Hz." in said
    alice = who("alice")
    assert alice["design"]["age"]["value"] == 35
    (phase,) = alice["phases"]
    assert (phase["chapter"], phase["design"]["age"]["value"]) == (1, 70)
    assert "1. Years later" in ok(run("cast", house))
    ok(run("cast", "hear", house, "alice", "--stretch", 1))
    assert "has no stretch 2" in run("cast", "hear", house, "alice", "--stretch", 2).stderr


def test_a_stretch_is_moved_named_and_removed(run: Run, house: str, who) -> None:
    ok(run("cast", "add-stretch", house, "alice", "--chapter", 2, "--name", "Old"))
    ok(run("cast", "add-stretch", house, "alice", "--chapter", 3, "--name", "Ill", "--glide"))
    moved = ok(run("cast", "change-stretch", house, "alice", 2, "--line", "c0-p2-s1"))
    assert "Stretch 1, “Ill”, begins with chapter 1, paragraph 3." in moved
    named = ok(run("cast", "change-stretch", house, "alice", 1, "--name", "Cold", "--no-glide"))
    assert "“Cold”" in named
    assert [p["label"] for p in who("alice")["phases"]] == ["Cold", "Old"]
    assert not who("alice")["phases"][0]["glide"]
    gone = ok(run("cast", "remove-stretch", house, "alice", 1))
    assert "“Cold” is gone; the voice of Alice goes on as before." in gone
    assert [p["label"] for p in who("alice")["phases"]] == ["Old"]
    assert run("cast", "change-stretch", house, "alice", 1).exit_code == 2
    assert run("cast", "remove-stretch", house, "alice", 4).exit_code == 1
    assert run("cast", "add-stretch", house, "alice", "--line", "c0-p99-s0").exit_code == 1


def test_changes_are_also_told_as_data(run: Run, house: str) -> None:
    changed = json.loads(ok(run("cast", "lock", house, "alice", "--json")))
    assert (changed["id"], changed["voice_locked"]) == ("alice", True)
    merged = json.loads(ok(run("cast", "merge", house, "tom", "alice", "--json")))
    assert len(merged["characters"]) == 2
