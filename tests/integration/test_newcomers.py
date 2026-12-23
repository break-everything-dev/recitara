"""Somebody whom the reading missed joins the cast, says their line, and stays."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from http_helpers import finish
from studio_fakes import ToneEngine

from recitara.analysis import analyse_book
from recitara.casting import design_voice
from recitara.contract.casts import VoiceKind
from recitara.contract.errors import InvalidChangeError, NotFoundError, NotReadyError
from recitara.contract.requests import LineRef, NewCharacterRequest
from recitara.domain.cast import Character
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender
from recitara.project.studio import Studio


@pytest.fixture
def studio(make_studio) -> Studio:
    """The real reading by rules and the real casting on paper; only the voices are fakes."""
    return make_studio(ToneEngine(), analyse_book=analyse_book, design_voice=design_voice)


@pytest.fixture
def house(studio: Studio, book_file: Path) -> str:
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id, provider="none")
    return project_id


def add(studio: Studio, project: str, name: str, voice: VoiceKind, **more: object) -> Character:
    return studio.newcomers.add(project, NewCharacterRequest(name=name, voice=voice, **more))


def line_of(studio: Studio, project: str, speaker: str) -> LineRef:
    script = studio.scripts.get(project, 0)
    return LineRef(chapter=0, segment=next(s.id for s in script.segments if s.speaker == speaker))


def speaker_of(studio: Studio, project: str, line: LineRef) -> tuple[str, Basis]:
    segments = studio.scripts.get(project, line.chapter).segments
    found = next(s for s in segments if s.id == line.segment)
    return found.speaker, found.speaker_basis


def test_somebody_new_gets_a_voice_and_their_line_at_once(studio: Studio, house: str) -> None:
    line = line_of(studio, house, "tom")
    before = studio.casts.get(house).get("tom")
    ghost = add(studio, house, "  Lady   Agatha ", VoiceKind.WOMAN, age=71, line=line)
    assert (ghost.id, ghost.name) == ("lady-agatha", "Lady Agatha")
    assert ghost.voices
    for said, value in ((ghost.design.gender, Gender.FEMALE), (ghost.design.age, 71)):
        assert (said.value, said.basis) == (value, Basis.USER)
    assert ghost.design.pace.basis is Basis.INFERRED
    assert ghost.design.pace.reason
    assert speaker_of(studio, house, line) == ("lady-agatha", Basis.USER)
    assert ghost.line_count == 1
    after = studio.casts.get(house).get("tom")
    assert before is not None
    assert after is not None
    assert after.line_count == before.line_count - 1


def test_what_the_user_did_not_say_is_worked_out(studio: Studio, house: str) -> None:
    child = add(studio, house, "Virginia", VoiceKind.CHILD)
    assert (child.design.age.value, child.design.age.basis) == (9, Basis.INFERRED)
    assert "a child" in child.design.age.reason
    assert child.design.gender.value is Gender.FEMALE, "by the name"
    old = add(studio, house, "Old Ben", VoiceKind.MAN)
    assert old.design.age.value > 60
    assert old.design.age.basis is Basis.INFERRED


@pytest.mark.parametrize("chapters", [None, [0]])
def test_a_new_reading_keeps_them(studio: Studio, house: str, chapters: list[int] | None) -> None:
    line = line_of(studio, house, "tom")
    ghost = add(studio, house, "Lady Agatha", VoiceKind.WOMAN, age=71, line=line)
    silent = add(studio, house, "The gardener", VoiceKind.MAN)
    studio.reading.analyse(house, provider="none", chapters=chapters)
    cast = studio.casts.get(house)
    assert cast.get("lady-agatha") == ghost
    kept = cast.get("the-gardener")
    assert kept is not None, "also without a line"
    assert (kept.design, kept.voices) == (silent.design, silent.voices)
    assert speaker_of(studio, house, line) == ("lady-agatha", Basis.USER)


def test_nobody_joins_twice_or_for_a_line_that_is_not_there(studio: Studio, house: str) -> None:
    cast = studio.casts.get(house)
    tom = cast.get("tom")
    assert tom is not None
    studio.casts.replace_character(house, tom.model_copy(update={"aliases": ("the boy",)}))
    with pytest.raises(InvalidChangeError, match="in the cast already"):
        add(studio, house, "TOM", VoiceKind.MAN)
    with pytest.raises(InvalidChangeError, match="“The boy” is in the cast already as Tom"):
        add(studio, house, "The boy", VoiceKind.CHILD)
    with pytest.raises(InvalidChangeError, match="needs a name"):
        add(studio, house, "   ", VoiceKind.MAN)
    with pytest.raises(InvalidChangeError, match="not a child any more"):
        add(studio, house, "Agatha", VoiceKind.CHILD, age=40)
    with pytest.raises(NotFoundError):
        add(studio, house, "Agatha", VoiceKind.WOMAN, line=LineRef(chapter=0, segment="ghost"))
    assert studio.casts.get(house).get("agatha") is None


def test_names_that_look_alike_as_an_id_stay_two_people(studio: Studio, house: str) -> None:
    ids = [add(studio, house, name, VoiceKind.MAN).id for name in ("Nárrator", "Tòm", "王")]
    assert ids == ["narrator-2", "tom-2", "speaker"]


def test_without_an_engine_they_wait_for_a_voice_like_everybody(
    make_studio, book_file: Path
) -> None:
    engine = ToneEngine()
    studio = make_studio(engine)
    project = studio.intake.from_paths([book_file]).id
    with pytest.raises(NotReadyError):
        add(studio, project, "Agatha", VoiceKind.WOMAN)
    studio.reading.analyse(project, provider="home")
    engine.available = False
    assert add(studio, project, "Agatha", VoiceKind.WOMAN).voices == {}
    engine.available = True
    voiced = studio.casts.voice_everyone(project).get("agatha")
    assert voiced is not None
    assert voiced.voices


def test_they_come_in_through_the_api(client: TestClient, project: str) -> None:
    line = {"chapter": 0, "segment": client.get(f"{project}/script/0").json()["segments"][1]["id"]}
    body = {"name": "Agatha", "voice": "woman", "line": line}
    added = client.post(f"{project}/cast", json=body)
    assert added.status_code == 201, added.text
    fresh = {"If-Match": added.headers["etag"]}
    changed = {**added.json(), "summary": "The ghost"}
    assert client.put(f"{project}/cast/agatha", json=changed, headers=fresh).status_code == 200
    assert client.post(f"{project}/cast", json=body).status_code == 422
    assert client.post(f"{project}/cast", json={**body, "voice": "dog"}).status_code == 422
    finish(client, f"{project}/analyse")
    segments = client.get(f"{project}/script/0").json()["segments"]
    assert next(s["speaker"] for s in segments if s["id"] == line["segment"]) == "agatha"
