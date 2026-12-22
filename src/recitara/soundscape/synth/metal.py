"""Iron and steel in motion: chains and armour."""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.toolkit import Curve, Rng, burst, in_room, place, ring, unit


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


def armour_crash(rng: Rng) -> Samples:
    """A suit of armour comes off its stand and goes to pieces on a stone floor.

    The large plates land first and hardest. What follows are the small ones, each bouncing
    a few times, faster and softer, and at the very end one that rocks to a standstill.
    """
    canvas = np.zeros((round(6.5 * RATE), 2), np.float32)
    for index in range(16):
        large = max(0.0, 1.0 - index / 9)
        plate = _plate(rng, size=0.25 + 0.75 * large)
        moment = 0.03 + (0.0 if index == 0 else rng.uniform(0.0, 0.25 + 0.10 * index))
        force, pan = 0.35 + 0.65 * large, rng.uniform(-0.6, 0.6)
        gap = rng.uniform(0.10, 0.24)
        for _ in range(int(rng.integers(3, 8))):
            place(canvas, [(moment * RATE, plate * force * rng.uniform(0.7, 1.0), pan)])
            moment += gap
            force *= rng.uniform(0.45, 0.7)
            gap *= rng.uniform(0.62, 0.85)
    helmet, moment, gap = _plate(rng, size=0.45), rng.uniform(1.5, 1.8), 0.23
    for index in range(18):
        place(canvas, [(moment * RATE, helmet * 0.30 * 0.88**index, 0.35)])
        moment += gap
        gap *= 0.88
    thud = burst(rng, 0.25, attack_s=0.002)
    thud = np.convolve(thud, np.hanning(160) / 12, "same")
    place(canvas, [(0.03 * RATE, thud, 0.0)])
    return in_room(rng, unit(canvas), seconds=2.2, wet=0.35, damping_hz=3500)


def _plate(rng: Rng, *, size: float) -> Curve:
    """Sheet steel, beaten and curved: many crowded tones, damped by straps and rivets."""
    count = 34
    lowest = 260 / size**0.6
    tones = lowest * (1 + np.sort(rng.random(count)) * 24)
    tones = np.minimum(tones, 15_000)
    decay = (0.05 + 0.22 * size) * (lowest / tones) ** 0.45 * rng.uniform(0.5, 1.4, count)
    level = (lowest / tones) ** 0.15 * rng.uniform(0.3, 1.0, count)
    sound = ring(rng, tones, decay, level, 1.0)
    blow = burst(rng, 0.012, attack_s=0.0002)
    sound[: len(blow)] += 2.5 * blow
    sound *= np.minimum(np.arange(len(sound)) / 12, 1.0)
    return np.asarray(sound / np.abs(sound).max())
