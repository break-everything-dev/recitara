"""Words about the finished files, and where copies of them go."""

import re
from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.projects import ChapterInfo, OutputFile, StageState
from recitara.contract.wording.format import count
from recitara.desktop.model.making import describe_files
from recitara.desktop.model.output import in_words
from recitara.domain.settings import OutputSettings

_NOT_IN_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


class Band(NamedTuple):
    """What the band above the player says."""

    ready: bool
    title: str
    text: str
    stale: str
    """What makes the files out of date, or nothing."""
    write: str
    """What the button for writing them says."""


def band(
    files: Sequence[OutputFile],
    chapters: Sequence[ChapterInfo],
    exported: StageState,
    output: OutputSettings,
) -> Band:
    """Say whether there are files, what they are, and what is missing in them."""
    ready, formats = bool(files), in_words(output)
    missing = sum(not c.excluded and not c.has_audio for c in chapters)
    what = f"{describe_files(files)}." if ready else f"As {formats}, for any player."
    holes = (
        f" {count(missing, 'chapter is', 'chapters are')} not recorded yet and "
        f"{'missing' if ready else 'will be missing'}."
        if missing
        else ""
    )
    changed = exported.message or "Something changed since these files were written."
    return Band(
        ready=ready,
        title="Your audiobook is ready" if ready else "Take it with you",
        text=what + holes,
        stale=changed if ready and exported.stale else "",
        write="Write the files again" if ready else f"Write {formats} files",
    )


def folder_name(title: str) -> str:
    """Return a name for a folder of copies that every file system takes."""
    name = " ".join(_NOT_IN_NAMES.sub(" ", title).split()).strip(". ")
    return name[:120].rstrip(". ") or "Audiobook"
