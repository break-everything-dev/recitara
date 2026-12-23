"""Turns a mix into the finished file: no overs, safely on disk, measured."""

import errno
import os
import shutil
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import soundfile

from recitara.audio.limiter import Limiter
from recitara.audio.loudness import LoudnessMeter, PeakMeter
from recitara.audio.resample import WORKING_RATE, resample_stream
from recitara.domain.clip import Samples
from recitara.domain.settings import OutputSettings
from recitara.render.leftovers import remove_leftovers
from recitara.render.mixing import Mixer

MIX_VERSION = 3
"""Raise it whenever a change to the code alters pauses, levels, background or mastering."""


@dataclass(frozen=True, slots=True)
class Mastered:
    """Measurements of the finished file."""

    duration_s: float
    loudness_lufs: float
    peak_dbtp: float


_NO_ROOM = 1_000_000
"""Bytes. Blocks are written while they last, so a full disk still has a few of them free."""


def master(
    mixer: Mixer, settings: OutputSettings, target: Path, *, on_block: Callable[[], None]
) -> Mastered:
    """Write the mix to ``target`` as 24-bit FLAC and return what was measured.

    ``on_block`` is called often and may raise to cancel. The file appears under its name
    only when it is complete.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    # Renders used to park the mix in folders; those left behind can be gigabytes.
    remove_leftovers(target.parent, ".mix-*", ".*.part")
    draft = target.with_name(f".{target.name}.part")
    try:
        result = _write(mixer, draft, settings, on_block)
        draft.replace(target)
    except soundfile.LibsndfileError as error:
        # The library says "System error" whatever happened, but here the user can help.
        if shutil.disk_usage(target.parent).free < _NO_ROOM:
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), str(target)) from error
        raise
    finally:
        draft.unlink(missing_ok=True)
    return result


def _write(
    mixer: Mixer, path: Path, settings: OutputSettings, on_block: Callable[[], None]
) -> Mastered:
    rate = max(WORKING_RATE, settings.sample_rate)
    loudness, peak = LoudnessMeter(rate), PeakMeter()
    frames = 0
    limited = _limited(mixer, settings.peak_dbtp)
    with soundfile.SoundFile(
        path, "w", rate, mixer.channels, format="FLAC", subtype="PCM_24"
    ) as file:
        for block in resample_stream(limited, WORKING_RATE, rate):
            on_block()
            loudness.feed(block)
            peak.feed(block)
            file.write(block)
            frames += len(block)
    return Mastered(frames / rate, loudness.integrated(), peak.dbtp)


def _limited(mixer: Mixer, ceiling_dbtp: float) -> Iterator[Samples]:
    limiter = Limiter(WORKING_RATE, gain_db=0.0, ceiling_dbtp=ceiling_dbtp)
    for block in mixer.blocks():
        yield limiter.process(block)
    yield limiter.finish()
