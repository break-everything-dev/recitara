"""Casts as files: what goes in comes out, and nothing else gets in."""

import json
import zipfile
from pathlib import Path

import pytest

from recitara.casting import CastFileError, export_cast, import_cast
from recitara.domain.cast import Cast, Character, VoicePhase
from recitara.domain.voice import EngineVoice, VoiceDesign


def cloned(recording: Path | str) -> EngineVoice:
    return EngineVoice(engine="cloner", params={"reference_audio": str(recording), "speed": 1.0})


def cast_with(*voices: EngineVoice) -> Cast:
    first, *later = voices
    phases = tuple(
        VoicePhase(
            label=str(n), chapter=n, paragraph=0, design=VoiceDesign(), voices={"cloner": voice}
        )
        for n, voice in enumerate(later)
    )
    jane = Character(id="jane", name="Jane", voices={"cloner": first}, phases=phases)
    return Cast(title="Book One", characters=(jane,))


def archive(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as file:
        for name, content in entries.items():
            file.writestr(name, content)
    return path


def test_a_cast_travels_with_its_recordings(tmp_path: Path) -> None:
    young, old = tmp_path / "her voice.WAV", tmp_path / "old.flac"
    young.write_bytes(b"young")
    old.write_bytes(b"old")
    cast = cast_with(cloned(young), cloned(old), cloned(young))
    exported = export_cast(cast, tmp_path / "out" / "book.cast.zip")
    assert str(tmp_path) not in zipfile.ZipFile(exported).read("cast.json").decode()
    young.unlink()

    imported = import_cast(exported, tmp_path / "voices")
    jane = imported.characters[0]
    voices = [jane.voices["cloner"], *(phase.voices["cloner"] for phase in jane.phases)]
    contents = [Path(str(voice.params["reference_audio"])).read_bytes() for voice in voices]
    assert contents == [b"young", b"old", b"young"]
    assert len(list((tmp_path / "voices").iterdir())) == 2
    assert voices[0].params["speed"] == 1.0


def test_a_cast_without_recordings_comes_back_unchanged(tmp_path: Path) -> None:
    cast = cast_with(EngineVoice(engine="cloner", params={"blend": {"ann": 1}}))
    assert import_cast(export_cast(cast, tmp_path / "a.cast.zip"), tmp_path) == cast
    bare = tmp_path / "cast.json"
    bare.write_text(cast.model_dump_json())
    assert import_cast(bare, tmp_path) == cast


def test_a_missing_recording_is_reported_before_anything_is_written(tmp_path: Path) -> None:
    with pytest.raises(CastFileError, match=r"gone\.wav"):
        export_cast(cast_with(cloned(tmp_path / "gone.wav")), tmp_path / "a.cast.zip")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["../../evil.wav", "/etc/evil.wav", "voices/evil.sh", "x.wav"])
def test_recordings_with_suspicious_names_are_refused(tmp_path: Path, name: str) -> None:
    cast = cast_with(cloned(name)).model_dump_json().encode()
    source = archive(tmp_path / "evil.cast.zip", {"cast.json": cast, name: b"boo"})
    with pytest.raises(CastFileError, match="not a recording"):
        import_cast(source, tmp_path / "voices")
    assert [path.name for path in tmp_path.iterdir()] == ["evil.cast.zip"]


def test_climbing_out_of_the_recordings_folder_leads_nowhere(tmp_path: Path) -> None:
    name = "voices/../../evil.wav"
    cast = cast_with(cloned(name)).model_dump_json().encode()
    source = archive(tmp_path / "evil.cast.zip", {"cast.json": cast, name: b"boo"})
    imported = import_cast(source, tmp_path / "home" / "voices")
    stored = Path(str(imported.characters[0].voices["cloner"].params["reference_audio"]))
    assert stored.parent == tmp_path / "home" / "voices"
    assert not (tmp_path.parent / "evil.wav").exists()


def test_oversized_entries_are_refused(tmp_path: Path) -> None:
    bomb = archive(tmp_path / "bomb.cast.zip", {})
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as file:
        file.writestr("cast.json", b" " * 20_000_001)
    with pytest.raises(CastFileError, match="oversized"):
        import_cast(bomb, tmp_path)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"hello", "neither a zip nor JSON"),
        (b"[1, 2]", "not a valid cast"),
        (b'{"characters": [{"id": "Not An Id", "name": "x"}]}', "characters → 0 → id"),
        (json.dumps({"schema_version": 99}).encode(), "newer version"),
        (cast_with(cloned("/etc/passwd")).model_dump_json().encode(), r"as a \.cast\.zip"),
    ],
)
def test_files_that_are_no_casts_are_explained(
    tmp_path: Path, content: bytes, message: str
) -> None:
    source = tmp_path / "cast.json"
    source.write_bytes(content)
    with pytest.raises(CastFileError, match=message):
        import_cast(source, tmp_path)


def test_incomplete_and_truncated_archives_are_explained(tmp_path: Path) -> None:
    with pytest.raises(CastFileError, match=r"cast\.json is missing"):
        import_cast(archive(tmp_path / "a.zip", {"readme.txt": b""}), tmp_path)
    cast = cast_with(cloned("voices/001.wav")).model_dump_json().encode()
    with pytest.raises(CastFileError, match=r"voices/001\.wav is missing"):
        import_cast(archive(tmp_path / "b.zip", {"cast.json": cast}), tmp_path)
