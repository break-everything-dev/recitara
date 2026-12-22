"""Horns of the hunt, far away.

A hunting horn has no valves: all it can play are the natural harmonics of its tube. That,
the swell of each note and the woods in between are what makes it one. It plays a call, not
a tune; see ``docs/sounds.md`` for why the library has no music.
"""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.toolkit import Curve, Rng, drift, in_room, place, unit

# Harmonics of the tube and lengths in beats. The last note of each call is held.
_CALLS = (
    ((4, 0.5), (6, 1.5), (6, 0.5), (8, 1.5), (6, 3.5)),
    ((6, 0.5), (6, 0.5), (8, 2.0), (6, 0.5), (6, 0.5), (8, 3.5)),
    ((4, 1.0), (6, 0.5), (8, 0.5), (8, 0.5), (6, 1.0), (8, 3.0)),
)


def hunting_horns(rng: Rng) -> Samples:
    """Two or three horns call across a valley; the echo is as loud as they are."""
    canvas = np.zeros((9 * RATE, 2), np.float32)
    root = rng.uniform(70, 80)
    call = _CALLS[int(rng.integers(len(_CALLS)))]
    for player in range(3):
        moment = 0.05 + rng.uniform(0, 0.05)
        tuning = root * 2 ** (rng.normal(0, 5) / 1200)
        pan = -0.3 + 0.3 * player
        for harmonic, beats in call:
            seconds = beats * 0.36
            note = _blown(rng, tuning * harmonic, seconds + 0.06)
            place(canvas, [(moment * RATE, note, pan)])
            moment += seconds
    hertz = np.fft.rfftfreq(len(canvas), 1 / RATE)
    air = 1 / (1 + (hertz / 1300) ** 2)
    far = np.fft.irfft(np.fft.rfft(canvas, axis=0) * air[:, None], len(canvas), axis=0)
    return in_room(rng, unit(far), seconds=3.2, wet=0.5, damping_hz=1200)


def _blown(rng: Rng, pitch: float, seconds: float) -> Curve:
    """One brass note. The harder it is blown, the brighter it gets."""
    length = round(seconds * RATE)
    way = np.arange(length) / RATE
    swell = np.minimum(way / 0.05, 1.0) * np.minimum((seconds - way) / 0.09, 1.0)
    push = 0.75 + 0.25 * np.sin(np.pi * np.clip(way / seconds, 0, 1))
    loud = np.clip(swell, 0, 1) * push
    # The lips slide up to the note, and never hold it quite still.
    glide = 1 - 0.03 * np.exp(-way / 0.025) + 0.0016 * drift(rng, length, seconds / 3)
    angle = 2 * np.pi * np.cumsum(pitch * glide) / RATE
    sound = np.zeros(length)
    for overtone in range(1, 15):
        if pitch * overtone > 9000:
            break
        level = np.exp(-(((overtone - 2) / 4.5) ** 2)) * loud ** (1 + 0.35 * overtone)
        sound += level * np.sin(overtone * angle)
    breath = np.convolve(rng.standard_normal(length), np.hanning(25) / 12, "same")
    return np.asarray(sound + 0.05 * breath * loud)
