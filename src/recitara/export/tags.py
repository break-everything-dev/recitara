"""The words inside the files: tags, chapter marks and cover, as ffmpeg wants them."""

import base64
import struct
from collections.abc import Sequence
from pathlib import Path

from recitara.domain.book import BookMetadata
from recitara.domain.settings import AudioFormat

_NARRATOR = "Recitara"
_MP4 = (AudioFormat.M4A, AudioFormat.M4B)


def tags_for(
    metadata: BookMetadata, format_: AudioFormat, title: str, track: str = ""
) -> dict[str, str]:
    """The tags of one file, under the names that this format understands."""
    link = metadata.source_url
    values = {
        "title": title,
        "album": metadata.title,
        "artist": metadata.author,
        "album_artist": metadata.author,
        "composer": _NARRATOR,
        "genre": "Audiobook",
        "date": metadata.year,
        "track": track,
        # Only web addresses: anything else could be a path on the maker's computer.
        "comment": link if link.startswith(("http://", "https://")) else "",
    }
    if metadata.series:
        if format_ in _MP4:  # MP4 has no series tag; players read the grouping
            part = f" #{metadata.series_index}" if metadata.series_index else ""
            values["grouping"] = metadata.series + part
        else:
            values["SERIES"] = metadata.series
            values["SERIES-PART"] = metadata.series_index
    if format_ is AudioFormat.M4B:
        values["media_type"] = "2"  # the MP4 "stik" atom: this is an audiobook
    return {key: value for key, value in values.items() if value}


def ffmetadata(tags: dict[str, str], marks: Sequence[tuple[str, float, float]] = ()) -> str:
    """An ffmpeg metadata file with tags and ``(title, start, end)`` chapter marks."""
    lines = [";FFMETADATA1", *(f"{key}={_escape(value)}" for key, value in tags.items())]
    for title, start, end in marks:
        lines += [
            "[CHAPTER]",
            "TIMEBASE=1/1000000",
            f"START={round(start * 1e6)}",
            f"END={round(end * 1e6)}",
            f"title={_escape(title)}",
        ]
    return "\n".join(lines) + "\n"


def _escape(value: str) -> str:
    for char in ("\\", "=", ";", "#", "\n"):
        value = value.replace(char, "\\" + char)
    return value


def picture_block(cover: Path) -> str:
    """A FLAC picture block in base64: how Ogg files carry a cover."""
    data = cover.read_bytes()
    mime = b"image/png" if data.startswith(b"\x89PNG") else b"image/jpeg"
    # Type 3 is the front cover; size and colour depth may be left unstated (zero).
    header = (
        struct.pack(">II", 3, len(mime)) + mime + struct.pack(">IIIIII", 0, 0, 0, 0, 0, len(data))
    )
    return base64.b64encode(header + data).decode()
