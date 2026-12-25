"""Words about the finished files, and where copies of them go."""

import re
from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.projects import ChapterInfo, OutputFile, StageState
from recitara.contract.wording.format import capitalise, count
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
    """Why the files should be written again, or nothing."""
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
    # Files can be written for some chapters only, and then others can be recorded.
    absent = sum(c.has_audio and c.index in exported.pending for c in chapters)
    what = f"{describe_files(files)}." if ready else f"As {formats}, for any player."
    holes = (
        f" {count(missing, 'chapter is', 'chapters are')} not recorded yet and "
        f"{'missing' if ready else 'will be missing'}."
        if missing
        else ""
    )
    changed = exported.message or "Something changed since these files were written."
    reasons = [changed] if exported.stale else []
    if absent:
        chapters_are = count(absent, "more chapter is", "more chapters are")
        reasons.append(f"{capitalise(chapters_are)} recorded and not in these files.")
    whole = "Your audiobook is ready"
    title = "A part of your audiobook is ready" if missing or absent else whole
    again = "Write all chapters" if absent and not missing else "Write the files again"
    return Band(
        ready=ready,
        title=title if ready else "Take it with you",
        text=what + holes,
        stale=" ".join(reasons) if ready else "",
        write=again if ready else f"Write {formats} files",
    )


def folder_name(title: str) -> str:
    """Return a name for a folder of copies that every file system takes."""
    name = " ".join(_NOT_IN_NAMES.sub(" ", title).split()).strip(". ")
    return name[:120].rstrip(". ") or "Audiobook"
