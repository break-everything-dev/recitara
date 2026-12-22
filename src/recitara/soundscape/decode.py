"""Reads any audio file into stereo at 48 kHz."""

import shutil
import subprocess
from math import gcd
from pathlib import Path

import numpy as np
import soundfile
from scipy.signal import resample_poly

from recitara.domain.clip import Samples
from recitara.ports import RecitaraError
from recitara.soundscape.loudness import RATE
from recitara.soundscape.prepare import widened

_LONGEST_S = 600


class UnreadableSoundError(RecitaraError):
    """The file is not audio we can read."""


def decode_stereo(
    path: Path, *, start_s: float = 0.0, end_s: float | None = None, width: float = 0.5
) -> Samples:
    """Return the part of ``path`` between two times as 48 kHz stereo.

    Mono files are spread over two channels, ``width`` far. At most ten minutes are read.
    """
    samples, rate = _read(path)
    last = len(samples) if end_s is None else round(end_s * rate)
    part = samples[round(start_s * rate) : last]
    if not len(part):
        raise UnreadableSoundError(f"{path.name} contains no sound between the times given.")
    if rate != RATE:
        shared = gcd(rate, RATE)
        part = resample_poly(part, RATE // shared, rate // shared, axis=0)
    if _is_mono(part):
        return widened(part[:, 0], width=width)
    return np.asarray(part[:, :2], dtype=np.float32)


def duration_s(path: Path) -> float:
    """Length of an audio file in seconds."""
    try:
        return float(soundfile.info(path).duration)
    except soundfile.LibsndfileError:
        samples, rate = _read(path)
        return len(samples) / rate


def _read(path: Path) -> tuple[Samples, int]:
    try:
        with soundfile.SoundFile(path) as file:
            rate = int(file.samplerate)
            return file.read(_LONGEST_S * rate, dtype="float32", always_2d=True), rate
    except soundfile.LibsndfileError:
        return _read_with_ffmpeg(path), RATE


def _read_with_ffmpeg(path: Path) -> Samples:
    """Decode what libsndfile cannot, such as AAC."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RecitaraError(
            f"Reading {path.name} needs ffmpeg, which was not found. "
            "Install it, or convert the file to WAV or FLAC."
        )
    command = [ffmpeg, "-v", "error", "-nostdin", "-t", str(_LONGEST_S), "-i", str(path.resolve())]
    command += ["-map", "0:a:0", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"]
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode != 0 or not result.stdout:
        raise UnreadableSoundError(f"{path.name} is not an audio file that can be read.")
    return np.frombuffer(result.stdout, dtype="<f4").reshape(-1, 2).astype(np.float32)


def _is_mono(samples: Samples) -> bool:
    if samples.shape[1] == 1:
        return True
    difference = np.abs(samples[:, 0] - samples[:, 1]).max()
    return bool(difference < 1e-4)
