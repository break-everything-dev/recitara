"""Struck things: clocks, bells, doors, floors under feet, a heart."""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.toolkit import (
    Curve,
    Rng,
    burst,
    in_room,
    place,
    ring,
    slope,
    unit,
)


def clock_ticking(rng: Rng) -> Samples:
    """A long-case clock: tick and tock, one second apart, in a quiet room."""
    length = 40 * RATE
    canvas = np.zeros((length, 2), np.float32)
    case = rng.uniform(260, 1500, 9)
    strokes = [_beat_of_clock(rng, case, pitch) for pitch in (1.0, 0.86)]
    grains = (
        (0.2 * RATE + beat * RATE, strokes[beat % 2] * rng.uniform(0.92, 1.0), 0.12)
        for beat in range(40)
    )
    place(canvas, grains)
    return in_room(rng, unit(canvas), seconds=0.5, wet=0.3, damping_hz=2500)


def _beat_of_clock(rng: Rng, case: Curve, pitch: float) -> Curve:
    """The escapement unlocks, pushes and drops: three clicks that the ear hears as one."""
    beat = np.zeros(round(0.1 * RATE))
    for moment, level in ((0.0, 0.3), (0.0105, 1.0), (0.0215, 0.55)):
        tones = rng.uniform(750, 3600, 6) * pitch
        metal = ring(rng, tones, rng.uniform(0.001, 0.005, 6), 0.5, 0.03)
        click = np.convolve(burst(rng, 0.004, attack_s=0.0001), np.hanning(15) / 4, "same")
        metal[: len(click)] += 1.5 * click
        start = round(moment * RATE)
        beat[start : start + len(metal)] += level * metal
    wood = ring(rng, case * pitch, 0.004, 0.10, 0.08)
    beat[round(0.0105 * RATE) :][: len(wood)] += wood
    return np.asarray(beat / np.abs(beat).max())


# Partials of a tuned bell relative to its strike note, with strength and relative decay.
_BELL = np.array(
    [
        [0.5, 0.55, 1.00],
        [1.0, 0.80, 0.62],
        [1.19, 0.70, 0.50],
        [1.5, 0.28, 0.34],
        [2.0, 1.00, 0.36],
        [2.52, 0.30, 0.20],
        [2.67, 0.25, 0.20],
        [3.01, 0.45, 0.17],
        [4.10, 0.30, 0.11],
        [5.43, 0.20, 0.07],
        [6.79, 0.12, 0.05],
        [8.21, 0.08, 0.035],
    ]
)


def _bell(rng: Rng, *, note: float, hum_s: float, seconds: float, hardness: float) -> Curve:
    """A cast bell. No casting is perfectly round, so every partial is a slowly beating pair."""
    ratio, level, decay = _BELL.T
    level = level * ratio ** (hardness - 0.5)
    pitches = np.concatenate((note * ratio, note * ratio + rng.uniform(0.25, 1.1, len(ratio))))
    tone = ring(
        rng,
        pitches,
        np.tile(decay * hum_s / 3, 2),
        np.concatenate((level, level * rng.uniform(0.4, 0.8, len(ratio)))),
        seconds,
    )
    clang = ring(rng, note * rng.uniform(5, 14, 8), 0.018, 0.25 * (0.5 + hardness), 0.2)
    tone[: len(clang)] += clang
    onset = np.minimum(np.arange(len(tone)) / (0.0015 * RATE), 1.0)
    ending = np.minimum(np.arange(len(tone))[::-1] / (0.4 * len(tone)), 1.0)
    return np.asarray(tone * onset * ending**2 / np.abs(tone).max())


def tower_bell(rng: Rng) -> Samples:
    """One stroke of a great bell, heard from below the tower."""
    canvas = np.zeros((round(12.5 * RATE), 2), np.float32)
    tone = _bell(rng, note=rng.uniform(235, 300), hum_s=11, seconds=9.0, hardness=0.55)
    place(canvas, [(0.03 * RATE, tone, -0.1)])
    hertz = np.fft.rfftfreq(len(canvas), 1 / RATE)
    distant = np.fft.rfft(canvas, axis=0) * slope(-4, above=1500)(np.maximum(hertz, 1))[:, None]
    dry = np.fft.irfft(distant, len(canvas), axis=0).astype(np.float32)
    return in_room(rng, unit(dry), seconds=2.6, wet=0.35, damping_hz=1500)


def clock_stroke(rng: Rng) -> Samples:
    """One stroke of a house clock on its coiled gong."""
    canvas = np.zeros((6 * RATE, 2), np.float32)
    tone = _bell(rng, note=rng.uniform(300, 390), hum_s=6.5, seconds=5.0, hardness=0.6)
    place(canvas, [(0.02 * RATE, tone, 0.1)])
    return in_room(rng, unit(canvas), seconds=0.9, wet=0.25, damping_hz=2500)


def heartbeat(rng: Rng) -> Samples:
    """Lub-dub, heard from the inside. A little upper body keeps it audible on small speakers."""
    beats = 44
    length = round(beats * 60 / 66 * RATE)
    canvas = np.zeros((length, 2), np.float32)
    for index in range(beats):
        start = (index * 60 / 66 + rng.normal(0, 0.008)) * RATE + 0.05 * RATE
        for delay, pitch, level in ((0.0, 52, 1.0), (0.31, 68, 0.62)):
            place(canvas, [(start + delay * RATE, _thump(rng, pitch) * level, 0.0)])
    return in_room(rng, unit(canvas), seconds=0.25, wet=0.12, damping_hz=400)


def _thump(rng: Rng, pitch: float) -> Curve:
    time = np.arange(round(0.26 * RATE)) / RATE
    fall = pitch * (1 + 0.7 * np.exp(-time / 0.025))
    swing = np.sin(2 * np.pi * np.cumsum(fall) / RATE)
    swing = np.tanh(2.2 * swing) * np.minimum(time / 0.012, 1.0) * np.exp(-time / 0.055)
    flesh = np.convolve(rng.standard_normal(len(time)), np.ones(130) / 130, "same")
    return np.asarray(swing + 1.6 * flesh * np.exp(-time / 0.03) * np.minimum(time / 0.01, 1))


def door_knock(rng: Rng) -> Samples:
    """Knuckles on a panelled door: three or four raps, the first the most certain."""
    canvas = np.zeros((round(2.6 * RATE), 2), np.float32)
    panel = rng.uniform(0.85, 1.2) * np.array([118.0, 171, 243, 318, 455, 610, 880, 1240])
    moment = 0.04
    for index in range(int(rng.integers(3, 5))):
        level = 1.0 - 0.12 * index + rng.normal(0, 0.05)
        body = ring(rng, panel * rng.uniform(0.99, 1.01), 0.05 * (118 / panel) ** 0.55, 0.6, 0.3)
        knuckle = np.convolve(burst(rng, 0.009, attack_s=0.0008), np.hanning(20) / 5, "same")
        body[: len(knuckle)] += 0.9 * knuckle
        body *= np.minimum(np.arange(len(body)) / 24, 1.0)
        place(canvas, [(moment * RATE, body * level, 0.1)])
        moment += rng.uniform(0.19, 0.25)
    return in_room(rng, unit(canvas), seconds=0.55, wet=0.28, damping_hz=1800)


def footsteps(rng: Rng) -> Samples:
    """Someone crossing a wooden floor: seven unhurried steps, no two alike."""
    canvas = np.zeros((round(5.6 * RATE), 2), np.float32)
    moment = 0.05
    for index in range(7):
        level, pan = rng.uniform(0.6, 1.0), -0.45 + 0.15 * index
        left_foot = index % 2 == 0
        roll = rng.uniform(0.09, 0.14)
        heel, sole = _heel(rng, heavier=left_foot), _sole(rng)
        place(canvas, [(moment * RATE, level * heel, pan)])
        place(canvas, [((moment + roll) * RATE, 0.8 * level * sole, pan + 0.05)])
        moment += rng.normal(0.61, 0.03)
    return in_room(rng, unit(canvas), seconds=0.5, wet=0.3, damping_hz=2500)


def _heel(rng: Rng, *, heavier: bool) -> Curve:
    """The weight comes down: mostly the floor answering, with a short tap on top.

    A foot is soft and heavy where a knuckle is hard and light. The blow is therefore
    slower, and what follows is a dull, noisy give of the boards instead of a clear tone.
    """
    time = np.arange(round(0.2 * RATE)) / RATE
    fall = rng.uniform(62, 78) if heavier else rng.uniform(74, 92)
    weight = np.sin(2 * np.pi * fall * time) * np.exp(-time / 0.035)
    boards = np.convolve(rng.standard_normal(len(time)), np.hanning(130) / 11, "same")
    boards *= np.exp(-time / rng.uniform(0.022, 0.034))
    tap = np.convolve(burst(rng, 0.022, attack_s=0.0015), np.hanning(13) / 4, "same")
    step = 0.8 * weight + 0.9 * boards
    step[: len(tap)] += rng.uniform(0.7, 1.1) * tap
    return np.asarray(step * np.minimum(time / 0.003, 1.0))


def _sole(rng: Rng) -> Curve:
    """The rest of the foot follows: softer, longer, with a hint of a scrape."""
    seconds = rng.uniform(0.08, 0.16)
    scrape = burst(rng, seconds, attack_s=0.02) * rng.uniform(0.5, 1.0)
    return np.convolve(scrape, np.hanning(int(rng.integers(9, 25))) / 5, "same")
