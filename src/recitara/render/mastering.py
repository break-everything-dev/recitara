"""Turns a mix into the finished file: right loudness, no overs, safely on disk."""

import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile

from recitara.audio.limiter import Limiter
from recitara.audio.loudness import LoudnessMeter, PeakMeter
from recitara.audio.resample import WORKING_RATE, resample_stream
from recitara.domain.clip import Samples
from recitara.domain.settings import OutputSettings
from recitara.render.mixing import Mixer

_TOLERANCE_LU = 0.1
_PASSES = 4
_MOST_PUSH_DB = 6.0
"""Beyond this, more limiting only flattens the voice. The report shows what was reached."""
_BLOCK = 10 * WORKING_RATE


@dataclass(frozen=True, slots=True)
class Mastered:
    """Measurements of the finished file."""

    duration_s: float
    loudness_lufs: float
    peak_dbtp: float


def master(
    mixer: Mixer, settings: OutputSettings, target: Path, *, on_block: Callable[[], None]
) -> Mastered:
    """Write the mix to ``target`` as 24-bit FLAC and return what was measured.

    The mix goes to a temporary file first, because its loudness is only known at the end.
    ``on_block`` is called often and may raise to cancel; no partial file is left behind.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mix-", dir=target.parent) as folder:
        mix = Path(folder) / "mix.w64"
        loudness = _write_mix(mixer, mix, on_block)
        gain = settings.loudness_lufs - loudness if np.isfinite(loudness) else 0.0
        draft = Path(folder) / "master.flac"
        for _ in range(_PASSES):
            result = _write_master(mix, draft, gain, settings, on_block)
            missing = settings.loudness_lufs - result.loudness_lufs
            if not np.isfinite(missing) or abs(missing) <= _TOLERANCE_LU:
                break
            # The limiter eats part of every decibel; ask for as much more as it takes.
            yielded = min(max((result.loudness_lufs - loudness) / max(gain, 0.1), 0.3), 1.0)
            gain = min(gain + missing / yielded, settings.loudness_lufs - loudness + _MOST_PUSH_DB)
        draft.replace(target)
    return result


def _write_mix(mixer: Mixer, path: Path, on_block: Callable[[], None]) -> float:
    meter = LoudnessMeter(WORKING_RATE)
    with soundfile.SoundFile(
        path, "w", WORKING_RATE, mixer.channels, format="W64", subtype="FLOAT"
    ) as file:
        for block in mixer.blocks():
            on_block()
            meter.feed(block)
            file.write(block)
    return meter.integrated()


def _write_master(
    mix: Path, target: Path, gain_db: float, settings: OutputSettings, on_block: Callable[[], None]
) -> Mastered:
    rate = max(WORKING_RATE, settings.sample_rate)
    loudness, peak = LoudnessMeter(rate), PeakMeter()
    frames = 0
    with (
        soundfile.SoundFile(mix) as source,
        soundfile.SoundFile(
            target, "w", rate, source.channels, format="FLAC", subtype="PCM_24"
        ) as file,
    ):
        limited = _limited(source, gain_db, settings.peak_dbtp)
        for block in resample_stream(limited, WORKING_RATE, rate):
            on_block()
            loudness.feed(block)
            peak.feed(block)
            file.write(block)
            frames += len(block)
    return Mastered(frames / rate, loudness.integrated(), peak.dbtp)


def _limited(source: soundfile.SoundFile, gain_db: float, ceiling_dbtp: float) -> Iterator[Samples]:
    limiter = Limiter(WORKING_RATE, gain_db=gain_db, ceiling_dbtp=ceiling_dbtp)
    for block in source.blocks(_BLOCK, dtype="float32"):
        yield limiter.process(np.asarray(block, dtype=np.float32))
    yield limiter.finish()
