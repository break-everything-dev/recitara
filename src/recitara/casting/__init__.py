"""Turns character profiles into voices, and carries them from book to book."""

from recitara.casting.archive import CastFileError, export_cast, import_cast
from recitara.casting.assignment import assign_voices, needs_voice
from recitara.casting.design import design_voice
from recitara.casting.merging import merge_cast
from recitara.casting.playback import NotCastError, voice_for
from recitara.casting.recordings import with_located_recordings, with_portable_recordings
from recitara.casting.report import MergeAction, MergeEntry, MergeReport

__all__ = [
    "CastFileError",
    "MergeAction",
    "MergeEntry",
    "MergeReport",
    "NotCastError",
    "assign_voices",
    "design_voice",
    "export_cast",
    "import_cast",
    "merge_cast",
    "needs_voice",
    "voice_for",
    "with_located_recordings",
    "with_portable_recordings",
]
