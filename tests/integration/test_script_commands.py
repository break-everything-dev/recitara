"""Single lines and the sounds around them, corrected on the command line."""

import json
import re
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
def line(run: Run, house: str) -> Callable[[str], dict[str, Any]]:
    """Return a line of the first chapter as it is stored."""

    def look(name: str) -> dict[str, Any]:
        script = json.loads(ok(run("script", house, "--chapter", 1, "--json")))
        return next(s for s in script["segments"] if s["id"] == name)

    return look


# --- Who speaks -----------------------------------------------------------------------------


def test_a_line_is_given_to_somebody_else(run: Run, house: str, line) -> None:
    said = ok(run("script", "speaker", house, "c0-p3-s0", "Alice"))
    assert said.startswith('Alice: "Only the wind,"\n1 chapter has to be recorded again. Next: ')
    assert (line("c0-p3-s0")["speaker"], line("c0-p3-s0")["speaker_basis"]) == ("alice", "user")
    ok(run("script", "speaker", house, "c0-p3-s0", "narrator"))
    assert line("c0-p3-s0")["speaker"] == "narrator"
    assert "Did you mean alice?" in run("script", "speaker", house, "c0-p3-s0", "Alise").stderr
    assert "There is no line" in run("script", "speaker", house, "c0-p99-s0", "alice").stderr
    assert run("script", "speaker", house, "wind", "alice").exit_code == 2


def test_doubtful_lines_are_found_and_confirmed(run: Run, house: str, line) -> None:
    doubtful = run("script", house, "--doubtful")
    assert re.fullmatch(r'c0-p3-s0 +Tom +"Only the wind,"\s*', ok(doubtful))
    assert "recitara script confirm the-house LINE" in doubtful.stderr
    assert "no doubt" in ok(run("script", house, "--doubtful", "--chapter", 2))
    assert [s["id"] for s in json.loads(ok(run("script", house, "--doubtful", "--json")))] == [
        "c0-p3-s0"
    ]
    said = ok(run("script", "confirm", house, "c0-p3-s0"))
    assert said == "Confirmed 1 line. There is no doubt left.\n"
    assert (line("c0-p3-s0")["speaker"], line("c0-p3-s0")["speaker_basis"]) == ("tom", "user")
    assert "Say which chapter" in complaint(run("script", house))


# --- How it is said -------------------------------------------------------------------------


def test_a_line_is_directed(run: Run, house: str, line) -> None:
    how = ("--mood", "sad", "--strength", 80, "--loudness", "soft", "--pace", 0.8)
    states = ("--state", "sighing", "--state", "hoarse", "--note", "to herself")
    said = ok(run("script", "direct", house, "c0-p1-s0", *how, *states))
    assert said.startswith('Alice (sad, soft, sighing, hoarse, slowly): "Who is there?"\n1 chapter')
    delivery = line("c0-p1-s0")["delivery"]
    assert (delivery["emotion"], delivery["intensity"], delivery["pace"]) == ("sad", 0.8, 0.8)
    assert (delivery["note"], delivery["basis"]) == ("to herself", "user")
    ok(run("script", "direct", house, "c0-p1-s0", "--state", "", "--loudness", "loud"))
    delivery = line("c0-p1-s0")["delivery"]
    assert (delivery["emotion"], delivery["loudness"]) == ("sad", "loud")
    assert delivery["vocalisations"] == []
    ok(run("script", "direct", house, "c0-p1-s0", "--plain"))
    assert line("c0-p1-s0")["delivery"]["emotion"] == "neutral"


def test_a_direction_that_makes_no_sense_is_refused(run: Run, house: str) -> None:
    def refused(*how: object) -> str:
        return complaint(run("script", "direct", house, "c0-p1-s0", *how))

    assert "Say what to change" in refused()
    assert "Known are: panting, laughing" in refused("--state", "singing")
    assert "'--pace'" in refused("--pace", 3)
    assert "'--mood'" in refused("--mood", "odd")


def test_a_line_can_be_heard_before_it_is_recorded(run: Run, house: str) -> None:
    assert ok(run("script", "hear", house, "c0-p1-s0")).strip() == "c0-p1-s0.wav"
    assert Path("c0-p1-s0.wav").read_bytes()[:4] == b"RIFF"
    ok(run("script", "hear", house, "c0-p1-s0-u2", "--out", "x.wav"))
    assert Path("x.wav").read_bytes() == Path("c0-p1-s0.wav").read_bytes()


# --- What is heard around it ------------------------------------------------------------------


def test_a_sound_is_added_at_the_words_that_mention_it(run: Run, house: str) -> None:
    creak = ("c0-p2-s1", "a creak", "--at", "DOOR creaked", "--level", 40)
    added = ok(run("script", "add-sound", house, *creak))
    assert added.startswith("c0-own1: a creak at 40%, at “door creaked” in: Nobody answered.")
    ok(run("script", "add-sound", house, "c0-p1-s0", "knock"))
    script = json.loads(ok(run("script", house, "--chapter", 1, "--json")))
    text = 'The Door\n\n"Who is there?" said Alice.\n\nNobody answered. The door creaked.'
    places = [(c["sound"], text[c["at"] : c["until"]]) for c in script["cues"]]
    assert places == [("knock", "Who"), ("a creak", "door creaked")]
    missed = run("script", "add-sound", house, "c0-p2-s1", "bell", "--at", "bell")
    assert "“bell” is not in this line: Nobody answered." in missed.stderr


def test_backgrounds_come_and_go_one_at_a_time(run: Run, house: str) -> None:
    ok(run("script", "add-background", house, "c0-scene0", "wind", "--level", 5))
    both = ok(run("script", "add-background", house, "c0-scene0", "rain"))
    assert "~ wind at 5% throughout" in both
    assert "~ rain throughout" in both
    left = ok(run("script", "remove-background", house, "c0-scene0", "wind"))
    assert "wind" not in left
    assert "~ rain throughout" in left
    gone = run("script", "remove-background", house, "c0-scene0", "wind")
    assert "There is: rain." in gone.stderr
    assert "There is no scene" in run("script", "add-background", house, "c0-scene9", "x").stderr


def test_a_scene_takes_place_somewhere_else(run: Run, house: str) -> None:
    said = ok(run("script", "scene", house, "c0-scene0", "--setting", "an attic", "--room", "hall"))
    assert "Scene [c0-scene0]  an attic, calm, hall" in said


def test_a_sound_is_tried_before_a_book_uses_it(run: Run) -> None:
    tried = run("script", "try-sound", "Church bells / far away", "--throughout")
    assert ok(tried).strip() == "church-bells-far-away.wav"
    assert "Wind – très léger, CC0." in tried.stderr
    assert Path("church-bells-far-away.wav").read_bytes()[:4] == b"RIFF"
    assert run("script", "try-sound", "nothing").exit_code == 1


# --- The checks -----------------------------------------------------------------------------


def test_a_doubtful_line_is_accepted_after_listening(run: Run, house: str) -> None:
    before = run("check", house)
    assert before.exit_code == 3
    assert re.search(r"c0-p2-s1 +0:\d\d +failed +narrator", before.stdout)
    assert "recitara check accept the-house LINE" in before.stderr
    said = ok(run("check", "accept", house, "c0-p2-s1"))
    assert said == "1 line is fine and will not be mentioned again.\n"
    assert "1 found fine by you" in ok(run("check", "--chapters", "1", house))
    assert "Nobody had doubts" in ok(run("check", "accept", house, "c0-p2-s1"))
    assert "doubtful again" in ok(run("check", "accept", house, "c0-p2-s1", "--undo"))
    assert run("check", "show", house).exit_code == 3
    assert "no recording of a line" in run("check", "accept", house, "c0-p77-s0").stderr


def test_a_single_line_is_recorded_again(run: Run, house: str, line) -> None:
    result = run("check", "retake", house, "c0-p2-s1")
    assert result.exit_code == 3
    assert re.search(r"c0-p2-s1 +0:\d\d +failed +narrator", result.stdout)
    assert "recitara script direct" in result.stderr
    assert line("c0-p2-s1")["take"] == 1
    good = json.loads(ok(run("check", "retake", house, "c0-p1-s0", "--json")))
    assert [clip["utterance_id"] for clip in good] == ["c0-p1-s0"]
    assert run("check", "retake", house, "c0-p1-s0", "c0-p77-s0").exit_code == 1
    assert line("c0-p1-s0")["take"] == 1, "nothing changes if one of them is not there"


# --- What it is made of ---------------------------------------------------------------------


def test_the_licences_of_everything_can_be_read(run: Run) -> None:
    listed = ok(run("licences"))
    assert re.search(r"Literata +OFL-1\.1 +The typeface of words from a book", listed)
    parts = json.loads(ok(run("licences", "--json")))["components"]
    assert {"Recitara", "pydantic", "Lucide"} <= {part["name"] for part in parts}
    assert "SIL OPEN FONT LICENSE" in ok(run("licences", "literata")).upper()
    assert "Recitara has no part “windows”." in run("licences", "windows").stderr
