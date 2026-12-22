"""Adds up voices, rooms and background, block by block.

Nothing here holds more than a few seconds of the chapter in memory.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from recitara.audio.levels import Floats, from_db
from recitara.audio.noise import room_tone
from recitara.audio.resample import WORKING_RATE
from recitara.audio.rooms import reverberate
from recitara.domain.clip import AudioClip, Samples
from recitara.domain.script import Room
from recitara.render.cache import read_clip
from recitara.render.curves import STEP_S
from recitara.render.soundstage import Layer, Soundstage
from recitara.render.timeline import PlacedTake, Timeline

BLOCK_S = 10.0
_LINE_ABOVE_CHAPTER_DB = 0.4
"""Pauses and soft lines take this much away from the loudness of a usual chapter."""
_BOTH_SPEAKERS_DB = 3.01
"""A voice in the middle comes from two loudspeakers, which makes it this much louder."""


@dataclass(frozen=True, slots=True)
class _Sound:
    """Samples with a fixed place in the chapter."""

    start: int
    samples: Samples


def voice_level_db(loudness_lufs: float, *, stereo: bool) -> float:
    """Return the level of an ordinary line in each channel of a finished chapter."""
    return loudness_lufs + _LINE_ABOVE_CHAPTER_DB - (_BOTH_SPEAKERS_DB if stereo else 0.0)


class Mixer:
    """Mixes one chapter, already at its final loudness.

    The level is set by the voices, not by the chapter as a whole: an ordinary line is
    equally loud in every chapter, even if one of them is whispered from end to end.
    """

    def __init__(
        self,
        timeline: Timeline,
        rooms: Sequence[Room],
        stage: Soundstage,
        *,
        stereo: bool,
        loudness_lufs: float,
        seed: int,
    ) -> None:
        self._timeline = timeline
        self._rooms = rooms
        self._stage = stage
        self.channels = 2 if stereo else 1
        self.length = round(timeline.duration_s * WORKING_RATE)
        self._stage_gain = from_db(loudness_lufs + _LINE_ABOVE_CHAPTER_DB)
        self._voice_db = voice_level_db(loudness_lufs, stereo=stereo)
        self._air = room_tone(WORKING_RATE, seed=seed).samples

    def blocks(self) -> Iterator[Samples]:
        """Yield the chapter in order: ``(n,)`` for mono, ``(n, 2)`` for stereo."""
        waiting = list(zip(self._timeline.placed, self._rooms, strict=True))[::-1]
        sounding: list[_Sound] = []
        step = round(BLOCK_S * WORKING_RATE)
        for start in range(0, self.length, step):
            end = min(start + step, self.length)
            while waiting and round(waiting[-1][0].start_s * WORKING_RATE) < end:
                sounding.extend(self._voice(*waiting.pop()))
            out = np.zeros((end - start, self.channels), dtype=np.float32)
            out += _looped(self._air, start, end)[:, None]
            for sound in sounding:
                _add(out, start, sound)
            if self._stage.layers:
                out += self._background(start, end)
            sounding = [s for s in sounding if s.start + len(s.samples) > end]
            yield out if self.channels == 2 else out[:, 0]

    def _voice(self, placed: PlacedTake, room: Room) -> Iterator[_Sound]:
        start = round(placed.start_s * WORKING_RATE)
        dry = read_clip(placed.take.audio)
        clip = AudioClip(
            np.asarray(dry.samples * from_db(self._voice_db + placed.gain_db), dtype=np.float32),
            dry.sample_rate,
        )
        yield _Sound(start, clip.samples[:, None])
        echo = reverberate(clip, room)
        if echo is not None:
            yield _Sound(start, echo.samples)

    def _background(self, start: int, end: int) -> Samples:
        out = np.zeros((end - start, 2), dtype=np.float32)
        for layer in self._stage.layers:
            _add_layer(out, start, layer)
        out *= (_curve(self._stage.gain, start, end) * self._stage_gain)[:, None]
        return out


def _add(out: Samples, start: int, sound: _Sound) -> None:
    first = max(start, sound.start)
    last = min(start + len(out), sound.start + len(sound.samples))
    if last > first:
        out[first - start : last - start] += sound.samples[first - sound.start : last - sound.start]


def _add_layer(out: Samples, start: int, layer: Layer) -> None:
    begin = round(layer.start_s * WORKING_RATE)
    first = max(start, begin)
    last = min(start + len(out), round(layer.end_s * WORKING_RATE))
    if not layer.loops:
        last = min(last, begin + len(layer.samples))
    if last <= first:
        return
    piece = _looped(layer.samples, first - begin, last - begin)
    out[first - start : last - start] += piece * _curve(layer.amplitude, first, last)[:, None]


def _looped(samples: Samples, start: int, end: int) -> Samples:
    return np.take(samples, np.arange(start, end), axis=0, mode="wrap")


def _curve(values: Floats, start: int, end: int) -> Samples:
    """Read a slow curve at every sample between two positions of the chapter."""
    at = np.arange(start, end) / (STEP_S * WORKING_RATE)
    return np.asarray(np.interp(at, np.arange(len(values)), values), dtype=np.float32)
