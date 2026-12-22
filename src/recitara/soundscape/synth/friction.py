"""Things that stick and slip: hinges, floorboards, timbers, a scrubbing brush.

A creak is a train of tiny snaps. The surfaces hold until the pull is too strong, let go,
and hold again. The slower the movement, the further apart the snaps; what we hear as the
pitch of a creak is their rate, and the wood or iron around them gives it its colour.
"""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.toolkit import (
    HOP,
    Curve,
    Rng,
    band,
    burst,
    frame_hertz,
    in_room,
    noise,
    place,
    ring,
    sculpt,
    slope,
    texture,
    unit,
)


def creak(
    rng: Rng, *, seconds: float, pitch: float, unevenness: float = 0.03, brightness: float = 0.4
) -> Curve:
    """One creak. ``pitch`` is the average rate of snaps per second.

    A well-worn hinge snaps as evenly as a bowed string and squeals; dry timber is uneven
    and one can almost count the snaps.
    """
    length = round(seconds * RATE)
    knots = np.cumsum(rng.normal(0, 0.28, 7))
    speed = np.interp(np.linspace(0, 6, length), np.arange(7), knots - knots.mean())
    speed += 0.45 * np.sin(np.pi * np.linspace(0, 1, length))
    snaps = np.zeros(length)
    position = 0.0
    while position < length - 1:
        at = int(position)
        snaps[at] = rng.lognormal(0, 3 * unevenness)
        position += RATE / max(pitch * 2 ** speed[at] * rng.lognormal(0, unevenness), 3.0)
    modes = 14
    low, high = 300 + 300 * brightness, 2500 + 5000 * brightness
    tones = low * (high / low) ** np.sort(rng.random(modes))
    body = ring(rng, tones, rng.uniform(0.0015, 0.006, modes), rng.uniform(0.3, 1.0, modes), 0.05)
    snap = burst(rng, 0.0015, attack_s=0.00005)
    body[: len(snap)] += 1.5 * snap
    size = length + len(body)
    sound = np.fft.irfft(np.fft.rfft(snaps, size) * np.fft.rfft(body, size), size)
    way = np.linspace(0, 1, size)
    pull = np.interp(way * 6, np.arange(7), rng.uniform(0.35, 1.0, 7))
    sound = sound * pull * np.sin(np.pi * way**0.7) ** 1.4
    return np.asarray(sound / max(float(np.abs(sound).max()), 1e-9))


def timber(rng: Rng, *, seconds: float) -> Curve:
    """Wood under strain: a few uneven, countable snaps that crowd together and let go."""
    return creak(rng, seconds=seconds, pitch=rng.uniform(14, 48), unevenness=0.28, brightness=0.6)


def door_creak(rng: Rng) -> Samples:
    """An old door swinging slowly open on dry hinges."""
    canvas = np.zeros((round(4.8 * RATE), 2), np.float32)
    first = creak(rng, seconds=rng.uniform(1.3, 2.0), pitch=rng.uniform(170, 300), brightness=0.6)
    second = creak(rng, seconds=rng.uniform(0.8, 1.4), pitch=rng.uniform(260, 460), brightness=0.8)
    place(canvas, [(0.05 * RATE, first, -0.1), (rng.uniform(1.8, 2.2) * RATE, 0.7 * second, 0.05)])
    return in_room(rng, unit(canvas), seconds=0.8, wet=0.25)


def wood_creak(rng: Rng) -> Samples:
    """A floorboard, a stair or old panelling giving under a weight."""
    canvas = np.zeros((round(2.4 * RATE), 2), np.float32)
    long, after = timber(rng, seconds=rng.uniform(0.6, 1.1)), timber(rng, seconds=0.35)
    place(canvas, [(0.03 * RATE, long, 0.0), (rng.uniform(1.1, 1.4) * RATE, 0.4 * after, 0.05)])
    return in_room(rng, unit(canvas), seconds=0.5, wet=0.22)


def scrubbing(rng: Rng) -> Samples:
    """A stiff brush on floorboards, to and fro, with a breath after every few strokes."""
    length = round(6.4 * RATE) // HOP * HOP
    frames = length // HOP
    way = np.arange(frames) * HOP / RATE
    hertz = frame_hertz(1024)
    response = np.zeros((frames, len(hertz)))
    moment, stroke = 0.05, 0
    while moment < 5.7:
        seconds = rng.uniform(0.17, 0.22)
        inside = np.clip((way - moment) / seconds, 0, 1)
        push = np.sin(np.pi * inside**0.8) ** 0.7 * rng.uniform(0.75, 1.0)
        # Towards the body the bristles lie flatter and sound duller.
        forth = stroke % 2 == 0
        bristles = band(2600 if forth else 1900, 3.0)(hertz) + 0.5 * band(420, 1.2)(hertz)
        response += push[:, None] * bristles * (1.0 if forth else 0.75)
        moment += seconds * rng.uniform(1.0, 1.12)
        stroke += 1
        if stroke % 9 == 0:
            moment += rng.uniform(0.25, 0.45)
    grain = texture(rng, length, 1024, seconds=0.02, octaves=0.4, depth_db=3.0)
    source = noise(rng, length, slope(-2, above=800), togetherness=0.8)
    brush = sculpt(source, response * grain, window=1024)
    return in_room(rng, unit(brush), seconds=0.7, wet=0.25, damping_hz=2500)


def rustling_cloth(rng: Rng) -> Samples:
    """Skirts, sleeves, a curtain: cloth sliding over cloth as somebody moves."""
    length = round(4.2 * RATE) // HOP * HOP
    frames = length // HOP
    way = np.arange(frames) * HOP / RATE
    hertz = frame_hertz(1024)
    response = np.zeros((frames, len(hertz)))
    moment = 0.05
    while moment < 3.2:
        seconds = rng.uniform(0.25, 0.7)
        inside = np.clip((way - moment) / seconds, 0, 1)
        sweep = np.sin(np.pi * inside**0.6) ** 1.5 * rng.uniform(0.4, 1.0)
        # Cloth hisses higher the faster it slides, so each fold rises and falls.
        centre = rng.uniform(2200, 3600) * 2 ** (0.8 * sweep)
        hiss = np.exp(-2.77 * (np.log2(hertz / centre[:, None]) / 2.6) ** 2)
        response += sweep[:, None] * (hiss + 0.25 * band(500, 1.6)(hertz))
        moment += seconds * rng.uniform(0.5, 1.0)
    threads = texture(rng, length, 1024, seconds=0.012, octaves=0.3, depth_db=4.5)
    source = noise(rng, length, slope(-2, above=1500), togetherness=0.6)
    cloth = sculpt(source, response * threads, window=1024)
    return in_room(rng, unit(cloth), seconds=0.4, wet=0.15, damping_hz=2500)
