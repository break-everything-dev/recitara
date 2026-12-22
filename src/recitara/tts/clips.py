"""Turns whatever an engine returns into clean mono clips that join without a click."""

import io
from collections.abc import Sequence

import numpy as np
import numpy.typing as npt
import soundfile as sf

from recitara.domain.clip import AudioClip, Samples
from recitara.ports import RecitaraError

_FRAME_S = 0.01
_QUIET_DB = -50.0
"""Relative to the loudest frame. Final consonants such as f and t stay well above it."""
_LEAD_S = 0.03
_TAIL_S = 0.12
"""Kept after the last audible frame, so that a dying vowel is never cut."""
_FADE_S = 0.005
_JOIN_S = 0.18
"""Pause between the pieces of a text that was too long for one request."""


class SpeechError(RecitaraError):
    """An engine ran but did not produce usable speech."""


def to_clip(samples: npt.ArrayLike, sample_rate: int) -> AudioClip:
    """Convert integer or float samples, mono or stereo, to a mono float clip."""
    array = np.asarray(samples)
    scale = float(np.iinfo(array.dtype).max) if np.issubdtype(array.dtype, np.integer) else 1.0
    audio = array.astype(np.float32) / scale
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    return AudioClip(np.ascontiguousarray(audio, dtype=np.float32), sample_rate)


def decode_audio(data: bytes, *, source: str) -> AudioClip:
    """Decode a WAV, FLAC or MP3 file held in memory."""
    try:
        samples, rate = sf.read(io.BytesIO(data), dtype="float32")
    except sf.LibsndfileError as error:
        raise SpeechError(f"{source} returned something that is not audio: {error}") from error
    return to_clip(samples, int(rate))


def decode_pcm16(data: bytes, sample_rate: int) -> AudioClip:
    """Decode headerless 16-bit little-endian mono samples."""
    return to_clip(np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2"), sample_rate)


def trim_silence(clip: AudioClip) -> AudioClip:
    """Shorten the silence around the speech to a hair, without touching the speech.

    Engines pad their output differently. Even edges let the renderer decide on pauses.
    Returns an empty clip if there is nothing to hear.
    """
    frame = max(1, int(clip.sample_rate * _FRAME_S))
    count = len(clip.samples) // frame
    if count == 0:
        return AudioClip(clip.samples[:0], clip.sample_rate)
    frames = clip.samples[: count * frame].reshape(count, frame)
    level = np.sqrt(np.mean(np.square(frames, dtype=np.float64), axis=1))
    if level.max() < 1e-4:
        return AudioClip(clip.samples[:0], clip.sample_rate)
    heard = np.flatnonzero(level > level.max() * 10 ** (_QUIET_DB / 20))
    start = max(0, int(heard[0]) * frame - int(_LEAD_S * clip.sample_rate))
    end = min(len(clip.samples), int(heard[-1] + 1) * frame + int(_TAIL_S * clip.sample_rate))
    return AudioClip(_faded(clip.samples[start:end], clip.sample_rate), clip.sample_rate)


def join(clips: Sequence[AudioClip]) -> AudioClip:
    """Join pieces of one utterance with a short breath between them."""
    if len(clips) == 1:
        return clips[0]
    rate = clips[0].sample_rate
    gap = np.zeros(int(_JOIN_S * rate), dtype=np.float32)
    parts = [part for clip in clips for part in (clip.samples, gap)][:-1]
    return AudioClip(np.concatenate(parts), rate)


def _faded(samples: Samples, sample_rate: int) -> Samples:
    length = min(int(_FADE_S * sample_rate), len(samples) // 2)
    if length == 0:
        return samples
    ramp = np.linspace(0.0, 1.0, length, dtype=np.float32)
    faded = samples.copy()
    faded[:length] *= ramp
    faded[-length:] *= ramp[::-1]
    return faded
