"""Finished files, checked with ffprobe on a few seconds of tone."""

import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile

from recitara.domain.book import BookMetadata
from recitara.domain.settings import AudioFormat, OutputSettings
from recitara.export import FinishedChapter, export_book
from recitara.export.names import chapter_names, safe_name
from recitara.ports import RecitaraError

BOOK = BookMetadata(
    title="The Lane: A Tale",
    author="A. Writer; Jr. = #1",
    year="1906",
    series="Lanes",
    series_index="2",
    source_url="https://www.gutenberg.org/ebooks/99",
)
LENGTHS = (1.0, 1.5, 0.5)


def tone(path: Path, seconds: float, channels: int = 1, rate: int = 48000) -> Path:
    time = np.arange(int(seconds * rate)) / rate
    samples = 0.2 * np.sin(2 * np.pi * 220 * time)
    if channels == 2:
        samples = np.stack([samples, samples], axis=1)
    soundfile.write(path, samples, rate, subtype="PCM_24")
    return path


@pytest.fixture
def chapters(tmp_path: Path) -> list[FinishedChapter]:
    folder = tmp_path / "it's masters"
    folder.mkdir()
    return [
        FinishedChapter(
            index=i,
            title=f"Chapter {i + 1}: Door / Stair?",
            master=tone(folder / f"ch-{i}.flac", seconds),
            duration_s=seconds,
        )
        for i, seconds in enumerate(LENGTHS)
    ]


@pytest.fixture
def cover(tmp_path: Path) -> Path:
    path = tmp_path / "cover.jpg"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=red:s=64x64",
            "-frames:v",
            "1",
            str(path),
        ],
        check=True,
    )
    return path


def probe(path: Path) -> dict[str, Any]:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-of",
            "json",
            "-show_format",
            "-show_streams",
            "-show_chapters",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return dict(json.loads(out.stdout))


def tags(info: dict[str, Any]) -> dict[str, str]:
    """Container and audio-stream tags; Ogg keeps them on the stream."""
    found: dict[str, str] = {}
    for source in [*info["streams"], info["format"]]:
        found |= {k.lower(): v for k, v in source.get("tags", {}).items()}
    return found


def audio(info: dict[str, Any]) -> dict[str, Any]:
    return next(s for s in info["streams"] if s["codec_type"] == "audio")


def has_cover(info: dict[str, Any]) -> bool:
    return any(s["codec_type"] == "video" for s in info["streams"])


def export(
    chapters: list[FinishedChapter], out: Path, cover: Path | None = None, **settings: Any
) -> list[Path]:
    return export_book(BOOK, chapters, OutputSettings(**settings), out, cover=cover)


@pytest.mark.parametrize("format_", list(AudioFormat))
def test_every_format_carries_tags_and_no_local_paths(
    tmp_path: Path, chapters: list[FinishedChapter], cover: Path, format_: AudioFormat
) -> None:
    out = tmp_path / "out"
    written = export(chapters, out, cover, formats=(format_,))
    first = next(p for p in written if p.suffix == f".{format_}")
    info = probe(first)
    found = tags(info)
    assert found["album"] == BOOK.title
    assert found["artist"] == BOOK.author
    assert found["genre"] == "Audiobook"
    assert has_cover(info) == (format_ is not AudioFormat.WAV)
    for path in written:
        data = path.read_bytes()
        assert str(tmp_path).encode() not in data
        assert b"recitara-export-" not in data
    assert not list(out.glob(".*"))


def test_one_numbered_file_per_chapter_with_playlist_and_manifest(
    tmp_path: Path, chapters: list[FinishedChapter]
) -> None:
    out = tmp_path / "out"
    written = export(chapters, out)
    names = [f"0{n} - Chapter {n} - Door Stair.mp3" for n in (1, 2, 3)]
    assert [p.name for p in written] == [*names, "audiobook.json", "playlist.m3u8"]
    assert tags(probe(out / names[1]))["track"] == "2/3"
    assert tags(probe(out / names[1]))["composer"] == "Recitara"
    assert (out / "playlist.m3u8").read_text().splitlines()[2::2] == names
    manifest = json.loads((out / "audiobook.json").read_text())
    assert [(c["file"], c["duration_s"]) for c in manifest["chapters"]] == list(
        zip(names, LENGTHS, strict=True)
    )


def test_m4b_is_one_audiobook_with_exact_chapter_marks(
    tmp_path: Path, chapters: list[FinishedChapter], cover: Path
) -> None:
    written = export(chapters, tmp_path / "out", cover, formats=("m4b",))
    assert [p.name for p in written] == ["The Lane - A Tale.m4b", "audiobook.json"]
    info = probe(written[0])
    assert [(float(c["start_time"]), float(c["end_time"])) for c in info["chapters"]] == [
        (0.0, 1.0),
        (1.0, 2.5),
        (2.5, 3.0),
    ]
    assert info["chapters"][1]["tags"]["title"] == "Chapter 2: Door / Stair?"
    assert tags(info)["media_type"] == "2"
    assert tags(info)["grouping"] == "Lanes #2"
    assert has_cover(info)


def test_chapters_of_different_shapes_can_be_joined(tmp_path: Path) -> None:
    masters = [
        tone(tmp_path / "a.flac", 1.0, channels=1, rate=24000),
        tone(tmp_path / "b.flac", 1.0, channels=2, rate=48000),
    ]
    mixed = [
        FinishedChapter(index=i, title=str(i), master=m, duration_s=1.0)
        for i, m in enumerate(masters)
    ]
    written = export(mixed, tmp_path / "out", formats=("flac",), one_file_per_chapter=False)
    info = probe(written[0])
    assert float(info["format"]["duration"]) == pytest.approx(2.0, abs=0.01)
    assert audio(info)["channels"] == 2


@pytest.mark.parametrize(
    ("format_", "rate", "depth", "codec", "expected_rate"),
    [
        ("flac", 192000, 24, "flac", 192000),
        ("flac", 44100, 16, "flac", 44100),
        ("wav", 96000, 24, "pcm_s24le", 96000),
        ("wav", 22050, 16, "pcm_s16le", 22050),
        ("mp3", 192000, 24, "mp3", 48000),
        ("opus", 44100, 16, "opus", 48000),
        ("m4a", 96000, 16, "aac", 48000),
    ],
)
def test_sample_rate_and_depth_are_honoured_or_clamped(
    tmp_path: Path,
    chapters: list[FinishedChapter],
    format_: str,
    rate: int,
    depth: int,
    codec: str,
    expected_rate: int,
) -> None:
    written = export(
        chapters[:1], tmp_path / "out", formats=(format_,), sample_rate=rate, bit_depth=depth
    )
    stream = audio(probe(written[0]))
    assert (stream["codec_name"], int(stream["sample_rate"])) == (codec, expected_rate)
    if format_ == "flac":
        assert int(stream["bits_per_raw_sample"]) == depth


def test_credits_are_written_and_several_formats_get_their_own_playlists(
    tmp_path: Path, chapters: list[FinishedChapter]
) -> None:
    written = export_book(
        BOOK,
        chapters,
        OutputSettings(formats=("mp3", "flac")),
        tmp_path / "out",
        credits="Rain: someone, CC0",
    )
    names = {p.name for p in written}
    assert {"playlist-mp3.m3u8", "playlist-flac.m3u8", "credits.txt"} <= names


def test_a_broken_master_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "x.flac"
    broken.write_bytes(b"not audio")
    chapter = FinishedChapter(index=0, title="x", master=broken, duration_s=1)
    with pytest.raises(RecitaraError, match="cannot be read"):
        export([chapter], tmp_path / "out")


def test_ffmpegs_own_words_reach_the_user(tmp_path: Path, chapters: list[FinishedChapter]) -> None:
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"\xff\xd8\xffnonsense")
    with pytest.raises(RecitaraError, match=r"ffmpeg could not write the audio:\n.+"):
        export(chapters, tmp_path / "out", bad)


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ('What? "Now": <here>|', "What Now - here"),
        ("CON", "_CON"),
        ("trailing dots...", "trailing dots"),
        ("///", "Untitled"),
        ("Война и мир", "Война и мир"),
    ],
)
def test_names_are_safe_everywhere(title: str, name: str) -> None:
    assert safe_name(title) == name


def test_long_names_are_cut_by_bytes_and_numbers_are_padded() -> None:
    names = chapter_names(["é" * 500] * 120)
    assert names[0].startswith("001 - é")
    assert len(names[0].encode()) <= 160
