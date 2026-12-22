"""Atmosphere without an object: beds for scenes described only by their mood.

None of them has a tune or a pulse one could tap along to; music would tell the listener
what to feel. See ``docs/sounds.md`` for the reasoning, "eerie" in particular.
"""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.friction import timber
from recitara.soundscape.synth.toolkit import (
    HOP,
    Curve,
    Rng,
    band,
    bed_length,
    drift,
    frame_hertz,
    frames_of,
    in_room,
    noise,
    place,
    random_times,
    ring,
    sculpt,
    sketch,
    slope,
    stretched,
    unit,
    upsampled,
)


def eerie(rng: Rng) -> Samples:
    """A house that may not be empty: low beating drones, breathy whistles, far-off creaks."""
    length = bed_length(56)
    root = rng.uniform(52, 60)
    # A minor second and a tritone above the root never settle into a chord.
    drones = _drone(rng, length, root * np.array([1.0, 2.0, 2.0 * 2 ** (1 / 12), 2 * 2**0.5]))
    breath = _whistles(rng, length, (520, 690, 1130), sharpness=34)
    far = np.zeros((length, 2), np.float32)
    for moment in random_times(rng, length, 1 / 11):
        creak = timber(rng, seconds=rng.uniform(0.6, 1.8))
        place(far, [(moment, creak * rng.uniform(0.4, 1.0), rng.choice((-1, 1)) * 0.8)])
    far = in_room(rng, far, seconds=3.4, wet=0.8, damping_hz=1100)
    air = noise(rng, length, slope(-6, above=170), togetherness=0.15)
    return np.asarray(drones + 0.42 * breath + 0.40 * unit(far) + 0.22 * air)


def tense(rng: Rng) -> Samples:
    """Something is about to happen: a tight low cluster, a thin high edge, held breath."""
    length = bed_length(48)
    root = rng.uniform(62, 70)
    cluster = _drone(rng, length, root * np.array([1.0, 1.059, 2.0, 2.0 * 1.029]), sway=0.7)
    edge = _whistles(rng, length, (1960, 2080), sharpness=70)
    swell = 0.7 + 0.3 * np.tanh(drift(rng, length, 6.0))
    rumble = noise(rng, length, band(95, 1.2), togetherness=0.6)
    return np.asarray(cluster + 0.07 * edge + 0.35 * rumble * swell[:, None], np.float32)


def dreamy(rng: Rng) -> Samples:
    """Soft focus: open, airy tones that fade in and out of a slow haze."""
    length = bed_length(52)
    root = rng.uniform(105, 118)
    pads = _drone(rng, length, root * np.array([1.0, 1.5, 2.0, 3.0, 4.5]), sway=1.0)
    haze = _whistles(rng, length, (root * 6, root * 8, root * 9), sharpness=16)
    air = noise(rng, length, band(3200, 3.0), togetherness=0.1)
    return in_room(rng, pads + 0.35 * haze + 0.05 * air, seconds=4.0, wet=0.45)


def ethereal_music(rng: Rng) -> Samples:
    """Music from nowhere in particular: one pass of the haze, swelling and dying away.

    For stories in which somebody hears "strange music". It is a colour, not a melody.
    """
    way = np.linspace(0, 1, 15 * RATE)
    rise = np.sin(np.pi / 2 * np.minimum(way / 0.45, 1.0))
    fall = np.cos(np.pi / 2 * np.clip((way - 0.45) / 0.55, 0, 1))
    return np.asarray(dreamy(rng)[: len(way)] * (rise * fall**1.5)[:, None], np.float32)


def melancholy(rng: Rng) -> Samples:
    """Grey light and an empty room: a low, dark minor colour under a tired wind."""
    length = bed_length(52)
    root = rng.uniform(72, 80)
    drones = _drone(rng, length, root * np.array([1.0, 1.5, 2.0, 2.378]), sway=0.8)
    wind = _whistles(rng, length, (300, 410), sharpness=5)
    return in_room(rng, drones + 0.45 * wind, seconds=3.0, wet=0.35, damping_hz=1200)


def magical_shimmer(rng: Rng) -> Samples:
    """Light on water: tiny high glints, thickening and thinning, over a faint glow."""
    length = bed_length(48)
    glints = np.zeros((length, 2), np.float32)
    density = np.exp(1.1 * drift(rng, length, 5.0))
    for moment in random_times(rng, length, 7.0, density):
        pitch = 2100 * 2 ** rng.uniform(0, 1.9)
        parts = pitch * np.array([1.0, 2.76, 5.4]) * rng.uniform(0.998, 1.002, 3)
        parts = np.minimum(parts, 17_000)
        spark = ring(rng, parts, np.array([0.5, 0.2, 0.08]), np.array([1.0, 0.35, 0.12]), 1.4)
        spark *= np.minimum(np.arange(len(spark)) / 200, 1.0) * rng.lognormal(-1.2, 0.7)
        place(glints, [(moment, spark, rng.uniform(-1, 1))])
    root = rng.uniform(205, 235)
    glow = _drone(rng, length, root * np.array([1.0, 1.5, 2.0]), sway=1.0)
    halo = in_room(rng, unit(glints), seconds=3.5, wet=0.55, damping_hz=7000)
    return halo + 0.35 * glow


def _drone(rng: Rng, length: int, pitches: Curve, *, sway: float = 0.9) -> Samples:
    """Held tones, each doubled slightly out of tune so that it beats every few seconds.

    Left and right get different pairs, which makes the sound seem to come from nowhere.
    """
    points = length // 6  # plenty for tones this low, and much faster
    seconds = length / RATE
    way = np.arange(points) / points
    sound = np.zeros((length, 2))
    for index, pitch in enumerate(pitches):
        for side in range(2):
            slow = sketch(rng, seconds, 9.0 + 3 * index, roughness=0.35)
            swell = np.exp(0.45 * sway * stretched(slow, points))
            tone = np.zeros(points)
            for detune in (0.0, rng.uniform(0.11, 0.42)):
                for overtone, level in ((1, 1.0), (2, 0.33), (3, 0.16), (4, 0.07)):
                    # Whole cycles only: the circle must close.
                    cycles = round((pitch + detune) * overtone * seconds)
                    tone += level * np.sin(2 * np.pi * (cycles * way + rng.random()))
            sound[:, side] += upsampled(swell * tone, length) / (1 + index) ** 0.75
    return unit(sound)


def _whistles(rng: Rng, length: int, pitches: tuple[float, ...], *, sharpness: float) -> Samples:
    """Breath across the mouth of a bottle: noise that almost becomes a tone, then does not."""
    hertz = frame_hertz(4096)
    response = np.zeros((length // HOP, len(hertz)))
    for pitch in pitches:
        glide = frames_of(pitch * 2 ** (0.10 * drift(rng, length, 8.0, roughness=0.3)))
        presence = frames_of(np.maximum(drift(rng, length, 10.0) + 0.1, 0) ** 1.5)
        response += presence / np.sqrt(1 + (sharpness * (hertz / glide - glide / hertz)) ** 2)
    return unit(sculpt(noise(rng, length, slope(-2, above=300)), response, window=4096))
