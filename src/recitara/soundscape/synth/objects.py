"""Struck and moving things: clocks, bells, doors, chains, feet, a heart."""

import numpy as np

from recitara.domain.clip import Samples
from recitara.soundscape.loudness import RATE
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
    case = rng.uniform(170, 1900, 9)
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
    for moment, level in ((0.0, 0.35), (0.0105, 1.0), (0.0215, 0.5)):
        metal = ring(
            rng, rng.uniform(1800, 7500, 7) * pitch, rng.uniform(0.0008, 0.004, 7), 0.5, 0.03
        )
        click = burst(rng, 0.0025, attack_s=0.00005)
        metal[: len(click)] += 1.2 * click
        start = round(moment * RATE)
        beat[start : start + len(metal)] += level * metal
    wood = ring(rng, case * pitch, 0.006, 0.30, 0.08)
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


def church_bell(rng: Rng) -> Samples:
    """A tower bell heard from the churchyard: four slow strokes."""
    canvas = np.zeros((17 * RATE, 2), np.float32)
    note = rng.uniform(260, 340)
    strokes = [
        (
            (0.05 + 2.6 * index + rng.normal(0, 0.02)) * RATE,
            _bell(rng, note=note, hum_s=11, seconds=9.0, hardness=0.55) * rng.uniform(0.85, 1),
            -0.15,
        )
        for index in range(4)
    ]
    place(canvas, strokes)
    hertz = np.fft.rfftfreq(len(canvas), 1 / RATE)
    distant = np.fft.rfft(canvas, axis=0) * slope(-4, above=1500)(np.maximum(hertz, 1))[:, None]
    dry = np.fft.irfft(distant, len(canvas), axis=0).astype(np.float32)
    return in_room(rng, unit(dry), seconds=2.6, wet=0.35, damping_hz=1500)


def clock_striking(rng: Rng) -> Samples:
    """A house clock striking on its coiled gong, three strokes."""
    canvas = np.zeros((9 * RATE, 2), np.float32)
    note = rng.uniform(300, 390)
    for index in range(3):
        moment = (0.35 + 1.75 * index) * RATE
        tone = _bell(rng, note=note, hum_s=6.5, seconds=5.0, hardness=0.6)
        place(canvas, [(moment, tone, 0.1)])
    whirr = burst(rng, 0.3, attack_s=0.15) * 0.02
    place(canvas, [(0.02 * RATE, whirr, 0.1)])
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


def chains(rng: Rng) -> Samples:
    """Iron chains dragged and shaken: links striking links, in fits and starts."""
    canvas = np.zeros((round(4.6 * RATE), 2), np.float32)
    links = [_link(rng) for _ in range(36)]
    moment = 0.05
    while moment < 3.6:
        # One jerk of the chain: a dense clatter that thins out as the links settle.
        count = int(rng.integers(8, 30))
        spread = np.sort(rng.exponential(rng.uniform(0.07, 0.2), count))
        force = rng.lognormal(-0.2, 0.35)
        lean = rng.uniform(-0.35, 0.35)
        place(
            canvas,
            [
                (
                    (moment + later) * RATE,
                    links[rng.integers(36)] * force * rng.lognormal(-0.7, 0.6) * np.exp(-2 * later),
                    lean + rng.normal(0, 0.12),
                )
                for later in spread
                if moment + later < 4.0
            ],
        )
        moment += rng.uniform(0.3, 0.75)
    return in_room(rng, unit(canvas), seconds=1.1, wet=0.25, damping_hz=3500)


def _link(rng: Rng) -> Curve:
    """A forged link: stiff and small, so its tones are high and not in tune with each other."""
    base = rng.uniform(1100, 3000)
    ratio = np.array([1.0, 1.51, 2.32, 2.93, 4.05, 5.2, 6.9])
    tones = base * ratio * rng.uniform(0.96, 1.04, 7)
    clink = ring(rng, tones, rng.uniform(0.012, 0.06, 7), 1 / (1 + 0.15 * np.arange(7)), 0.22)
    tap = burst(rng, 0.003, attack_s=0.0001)
    clink[: len(tap)] += 1.4 * tap
    return np.asarray(clink / np.abs(clink).max())


def footsteps(rng: Rng) -> Samples:
    """Someone in hard shoes crossing a wooden floor: seven unhurried steps."""
    canvas = np.zeros((round(5.4 * RATE), 2), np.float32)
    boards = rng.uniform(0.9, 1.15) * np.array([72.0, 104, 151, 223, 310, 470])
    moment = 0.05
    for index in range(7):
        level, pan = rng.uniform(0.7, 1.0), -0.45 + 0.15 * index
        roll = rng.uniform(0.07, 0.10)
        place(canvas, [(moment * RATE, level * _heel(rng, boards), pan)])
        place(canvas, [((moment + roll) * RATE, 0.4 * level * _sole(rng), pan)])
        moment += rng.normal(0.60, 0.025)
    return in_room(rng, unit(canvas), seconds=0.6, wet=0.25, damping_hz=2500)


def _heel(rng: Rng, boards: Curve) -> Curve:
    """The heel lands: a dull thump in the floor and a short, hard click."""
    thump = ring(rng, boards * rng.uniform(0.94, 1.06, 6), 0.016, 0.7, 0.16)
    click = np.convolve(burst(rng, 0.016, attack_s=0.0006), np.hanning(9) / 3, "same")
    thump[: len(click)] += 1.1 * click
    return np.asarray(thump * np.minimum(np.arange(len(thump)) / 30, 1.0))


def _sole(rng: Rng) -> Curve:
    """The rest of the foot follows: softer, longer, with a hint of a scrape."""
    return np.convolve(burst(rng, 0.09, attack_s=0.012), np.hanning(17) / 5, "same")
