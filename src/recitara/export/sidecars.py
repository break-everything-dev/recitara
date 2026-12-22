"""The small files beside the audio: manifest, playlists and credits."""

import json
from collections.abc import Sequence
from itertools import accumulate
from pathlib import Path

from recitara.domain.book import BookMetadata
from recitara.export.encode import Master
from recitara.export.job import Outputs
from recitara.export.model import FinishedChapter


def write_sidecars(
    out_dir: Path,
    metadata: BookMetadata,
    chapters: Sequence[FinishedChapter],
    masters: Sequence[Master],
    outputs: Outputs,
    credits: str,
) -> list[Path]:
    """Write ``audiobook.json``, a playlist per chaptered format and ``credits.txt``."""
    written = [_manifest(out_dir / "audiobook.json", metadata, chapters, masters, outputs)]
    listed = [f for f, files in outputs.items() if len(files) > 1]
    for format_ in listed:
        name = "playlist.m3u8" if len(listed) == 1 else f"playlist-{format_}.m3u8"
        written.append(_playlist(out_dir / name, chapters, masters, outputs[format_]))
    if credits.strip():
        path = out_dir / "credits.txt"
        path.write_text(credits.rstrip() + "\n", encoding="utf-8")
        written.append(path)
    return written


def _manifest(
    path: Path,
    metadata: BookMetadata,
    chapters: Sequence[FinishedChapter],
    masters: Sequence[Master],
    outputs: Outputs,
) -> Path:
    """Describe the audiobook with file names only, so that the folder can be moved."""
    starts = [0.0, *accumulate(master.duration_s for master in masters)]
    listed = []
    for i, (chapter, master) in enumerate(zip(chapters, masters, strict=True)):
        files, offsets = {}, {}
        for format_, made in outputs.items():
            joined = len(made) != len(chapters)
            files[str(format_)] = made[0 if joined else i].name
            offsets[str(format_)] = round(starts[i], 3) if joined else 0.0
        listed.append(
            {
                "index": chapter.index,
                "title": chapter.title,
                "duration_s": round(master.duration_s, 3),
                "file": next(iter(files.values())),
                "files": files,
                "start_s": offsets,
            }
        )
    manifest = {
        **metadata.model_dump(exclude={"source_url"}),
        "source_url": metadata.source_url if metadata.source_url.startswith("http") else "",
        "duration_s": round(starts[-1], 3),
        "chapters": listed,
    }
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _playlist(
    path: Path,
    chapters: Sequence[FinishedChapter],
    masters: Sequence[Master],
    files: Sequence[Path],
) -> Path:
    lines = ["#EXTM3U"]
    for chapter, master, file in zip(chapters, masters, files, strict=True):
        lines += [
            f"#EXTINF:{round(master.duration_s)},{' '.join(chapter.title.split())}",
            file.name,
        ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
