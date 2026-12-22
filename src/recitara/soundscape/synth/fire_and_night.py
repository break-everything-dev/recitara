"""A crackling fire, and insects on a summer night."""

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.synth.toolkit import (
    HOP,
    Curve,
    Rng,
    band,
    bed_length,
    burst,
    drift,
    frame_hertz,
    frames_of,
    noise,
    place,
    random_times,
    sculpt,
    slope,
    texture,
    unit,
)


def crackling_fire(rng: Rng) -> Samples:
    """Flames flutter, resin hisses, wood splits in little volleys."""
    length = bed_length(42)
    hertz = frame_hertz(2048)
    flicker = np.exp(0.35 * drift(rng, length, 0.35, roughness=0.8))
    mood = np.exp(0.3 * drift(rng, length, 9.0))
    flames = frames_of(flicker * mood) / (1 + (hertz / 160) ** 1.5)
    hiss = 0.035 * frames_of(np.exp(0.7 * drift(rng, length, 1.8))) * band(5200, 3.0)(hertz)
    alive = texture(rng, length, 2048, seconds=0.12, octaves=0.6, depth_db=2.5)
    glow = unit(sculpt(noise(rng, length, slope(-0.5, above=100)), (flames + hiss) * alive))
    crackle = np.zeros((length, 2), np.float32)
    place(crackle, _volleys(rng, length))
    return 0.55 * glow + unit(crackle)


def _volleys(rng: Rng, length: int) -> list[tuple[float, Curve, float]]:
    """Cracks breed cracks: one split often sets off a handful of others."""
    grains = []
    for moment in random_times(rng, length, 5.0, np.exp(0.6 * drift(rng, length, 5.0))):
        pan = rng.normal(0, 0.3)
        strength = rng.lognormal(-1.3, 0.75)
        for index in range(1 + rng.poisson(2.2)):
            later = moment + rng.exponential(0.05) * RATE * index
            grains.append((later, _crackle(rng) * strength * rng.lognormal(0, 0.5), pan))
    for moment in random_times(rng, length, 0.35):
        grains.append((moment, _pop(rng) * rng.lognormal(-0.7, 0.4), rng.normal(0, 0.3)))
    return grains


def _crackle(rng: Rng) -> Curve:
    """A split in dry wood: hardly more than a click, brighter the smaller it is."""
    snap = burst(rng, rng.uniform(0.0008, 0.006), attack_s=0.00005)
    dulled = np.convolve(snap, np.hanning(int(rng.integers(3, 12))), "same")
    return np.asarray(dulled / np.abs(dulled).max())


def _pop(rng: Rng) -> Curve:
    """A pocket of steam or resin bursting: louder, duller, with a puff behind it."""
    snap = burst(rng, rng.uniform(0.008, 0.02), attack_s=0.0001)
    puff = burst(rng, 0.09, attack_s=0.004)
    puff[: len(snap)] += 4 * snap
    dulled = np.convolve(puff, np.hanning(int(rng.integers(9, 26))), "same")
    return np.asarray(dulled / np.abs(dulled).max())


def night_crickets(rng: Rng) -> Samples:
    """Field crickets near and far over a faint, steady trill, in still night air."""
    length = bed_length(44)
    field = np.zeros((length, 2), np.float32)
    for index in range(12):
        distance = 1.5 if index < 2 else rng.uniform(2.5, 6)
        pitch, pan = rng.uniform(4100, 5000), rng.uniform(-1, 1)
        chirp = _chirp(rng, pitch, distance)
        # A whole number of chirps fits the circle, so none is cut in two.
        rate = rng.uniform(1.7, 2.9)
        count = round(length / RATE * rate)
        moments = (np.arange(count) + rng.normal(0, 0.05, count)) * length / count
        singing = drift(rng, length, 14.0) > -0.9
        place(
            field,
            ((m, chirp * rng.uniform(0.75, 1.0), pan) for m in moments if singing[int(m) % length]),
        )
    trill = _trill(rng, length)
    air = noise(rng, length, slope(-4.5, above=200))
    return np.asarray(unit(field) + 0.5 * trill + 0.25 * air)


def _chirp(rng: Rng, pitch: float, distance: float) -> Curve:
    """Three or four strokes of the wing, each a pure tone that swells and sinks."""
    strokes = int(rng.integers(3, 5))
    stroke_s, gap_s = rng.uniform(0.014, 0.019), rng.uniform(0.031, 0.038)
    time = np.arange(round((strokes * gap_s + 0.05) * RATE)) / RATE
    envelope = np.zeros(len(time))
    for index in range(strokes):
        phase = (time - 0.005 - index * gap_s) / stroke_s
        inside = (phase > 0) & (phase < 1)
        envelope[inside] += (0.6 + 0.15 * index) * np.sin(np.pi * phase[inside]) ** 1.3
    fall = pitch * (1 - 0.02 * np.minimum(time / time[-1], 1))
    angle = 2 * np.pi * np.cumsum(fall) / RATE
    tone = np.sin(angle) + 0.08 / distance * np.sin(2 * angle)
    return np.asarray(envelope * tone / distance)


def _trill(rng: Rng, length: int) -> Samples:
    """Distant tree crickets: many near-equal tones that blur into a shimmer."""
    hertz = frame_hertz(2048)
    haze = np.zeros((length // HOP, len(hertz)))
    for centre in rng.uniform(2700, 3900, 6):
        pitch = centre * (1 + 0.012 * frames_of(drift(rng, length, 5.0)))
        calling = np.exp(0.8 * frames_of(drift(rng, length, 7.0)))
        haze += calling * band(1.0, rng.uniform(0.05, 0.16))(hertz / pitch)
    alive = texture(rng, length, 2048, seconds=0.06, octaves=0.2, depth_db=3.0)
    source = noise(rng, length, slope(0), togetherness=0.1)
    return unit(sculpt(source, haze * alive))
