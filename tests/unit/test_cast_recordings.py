"""Casts with recorded voices survive a move and name nobody's home folder."""

from pathlib import Path

import pytest

from recitara.casting import with_located_recordings, with_portable_recordings
from recitara.domain.cast import Cast, Character
from recitara.domain.voice import EngineVoice


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    for folder in ("models/voices", "projects/book/voices"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "models/voices/reader.wav").write_bytes(b"reader")
    (tmp_path / "projects/book/voices/aunt.wav").write_bytes(b"aunt")
    return tmp_path


def cast_of(*recordings: Path | str) -> Cast:
    return Cast(
        characters=tuple(
            Character(
                id=f"c{number}",
                name="C",
                voices={"e": EngineVoice(engine="e", params={"reference_audio": str(path)})},
            )
            for number, path in enumerate(recordings)
        )
    )


def recordings(cast: Cast) -> list[str]:
    return [str(c.voices["e"].params["reference_audio"]) for c in cast.characters]


def test_no_absolute_path_is_stored_and_all_are_found_after_a_move(home: Path) -> None:
    project = home / "projects/book"
    cast = cast_of(project / "voices/aunt.wav", home / "models/voices/reader.wav")
    stored = with_portable_recordings(cast, project)
    assert recordings(stored) == ["voices/aunt.wav", "models:voices/reader.wav"]
    assert with_located_recordings(stored, project) == cast

    renamed = project.rename(project.with_name("renamed"))
    found = recordings(with_located_recordings(stored, renamed))
    assert [Path(path).read_bytes() for path in found] == [b"aunt", b"reader"]


@pytest.mark.parametrize("gone", ["/gone/{}/{}/voices/{}", "C:\\gone\\{}\\{}\\voices\\{}"])
def test_absolute_paths_from_before_a_move_or_another_system_are_repaired(
    home: Path, gone: str
) -> None:
    old = cast_of(gone.format("projects", "old", "aunt.wav"), gone.format("r", "m", "reader.wav"))
    found = recordings(with_located_recordings(old, home / "projects/book"))
    assert [Path(path).read_bytes() for path in found] == [b"aunt", b"reader"]


def test_a_relative_path_cannot_leave_the_project(home: Path) -> None:
    sly = cast_of("../../models/voices/reader.wav", "models:../projects/book/voices/aunt.wav")
    assert with_located_recordings(sly, home / "projects/book") == sly


def test_a_cast_without_recordings_is_left_alone(home: Path) -> None:
    cast = Cast(characters=(Character(id="c", name="C"),))
    assert with_portable_recordings(cast, home) == with_located_recordings(cast, home) == cast
