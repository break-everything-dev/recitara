"""Sea, streams, dripping caves."""

import numpy as np

from recitara.domain.clip import Samples
from recitara.soundscape.loudness import RATE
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
    in_room,
    noise,
    place,
    random_times,
    sculpt,
    slope,
    texture,
    unit,
)


def sea_waves(rng: Rng, *, calm: float = 0.5) -> Samples:
    """Waves on a shore. Each one swells, breaks from one side to the other, and drains."""
    length = bed_length(52)
    frames = length // HOP
    hertz = frame_hertz(2048)
    clock = np.arange(frames) * HOP / RATE
    sound = np.zeros((length, 2), np.float32)
    count = round(length / RATE / (7.0 + 2 * calm))
    arrivals = (np.arange(count) + rng.uniform(-0.22, 0.22, count)) * length / RATE / count
    surf = np.zeros((2, frames, len(hertz)))
    for arrival in arrivals:
        size = rng.uniform(0.55, 1.0)
        travel = rng.uniform(0.3, 0.9) * rng.choice((-1, 1))
        for ear in range(2):
            since = (clock - arrival - (0.5 - ear) * travel) % (length / RATE)
            surf[ear] += size * _breaker(since, hertz, rng.uniform(1.5, 2.4))
    alive = texture(rng, length, 2048, seconds=0.1, octaves=0.5, depth_db=2.6)
    far = (
        0.07
        / (1 + (hertz / 700) ** 1.2)
        / (1 + (120 / hertz) ** 1.5)
        * (1 + 0.15 * frames_of(drift(rng, length, 9.0)))
    )
    source = noise(rng, length, slope(-2.0, above=700), togetherness=0.3)
    for ear in range(2):
        shaped = sculpt(source[:, ear : ear + 1], (surf[ear] + far) * alive)
        sound[:, ear] = shaped[:, 0]
    return sound


def _breaker(since: Curve, hertz: Curve, build_s: float) -> Curve:
    """Spectrum over time of one wave. ``since`` counts seconds and wraps around.

    A wave does not hit, it arrives: the roar swells for a second or two while the crest
    topples along the beach. The treble comes last and stays longest, as foam.
    """
    since = since[:, None]
    late = 0.35 * np.log2(np.maximum(hertz, 150) / 150) / 5  # treble lags behind the bass
    peak = build_s * (1.1 + late)
    side = np.where(since < peak, 0.42 * build_s, 0.55 * build_s + 0.5)
    crash = np.exp(-(((since - peak) / side) ** 2))
    after = np.maximum(since - peak, 0.0)
    foam = np.minimum(after / 0.8, 1.0) * np.exp(-after / 1.9)
    body = 1 / (1 + (hertz / 1300) ** 1.4) / (1 + (160 / hertz) ** 1.6)
    fizz = band(3800, 3.4)(hertz) + 0.5 * band(1500, 2.6)(hertz)
    return np.asarray(crash * (body + 0.12 * fizz) + 0.30 * foam * fizz)


def stream(rng: Rng) -> Samples:
    """A brook over stones. The gurgle is made of bubbles, each a tiny ringing cavity."""
    length = bed_length(40)
    bubbles = np.zeros((length, 2), np.float32)
    spots = [(rng.uniform(-0.9, 0.9), rng.uniform(0.6, 1.7)) for _ in range(7)]
    for pan, scale in spots:
        flow = np.exp(0.4 * drift(rng, length, 1.6))
        moments = random_times(rng, length, 110, flow)
        place(bubbles, ((m, _bubble(rng, scale), pan + rng.normal(0, 0.08)) for m in moments))
    hertz = frame_hertz(1024)
    rush = band(2600, 4.4)(hertz) + 0.55 * band(600, 2.6)(hertz)
    alive = texture(rng, length, 1024, seconds=0.12, octaves=0.4, depth_db=2.4)
    water = sculpt(noise(rng, length, slope(0)), rush * alive, window=1024)
    return unit(water) + 0.6 * unit(bubbles)


def _bubble(rng: Rng, scale: float) -> Curve:
    """A bubble rings lower the bigger it is, and rises a little as it nears the surface."""
    pitch = float(np.clip(scale * rng.lognormal(np.log(1150), 0.5), 280, 7000))
    decay = float(np.clip(5.5 / pitch, 0.001, 0.014))
    time = np.arange(round(decay * 6 * RATE)) / RATE
    glide = pitch * (1 + rng.uniform(0, 0.35) * time / decay * 0.4)
    wave = np.sin(2 * np.pi * np.cumsum(glide) / RATE + rng.uniform(0, 6.28))
    onset = np.minimum(time / 0.0008, 1.0)
    return np.asarray(wave * onset * np.exp(-time / decay) * rng.lognormal(-0.8, 0.7))


def cave_drips(rng: Rng) -> Samples:
    """Single drops falling into still water in a large stone space."""
    length = bed_length(48)
    drops = np.zeros((length, 2), np.float32)
    for _ in range(7):
        pan, pitch = rng.uniform(-0.9, 0.9), rng.uniform(600, 2400)
        gap = rng.uniform(1.7, 6.3)
        moments = np.arange(rng.uniform(0, gap), length / RATE, gap)
        moments += rng.normal(0, 0.12, len(moments))
        loud = rng.uniform(0.35, 1.0)
        place(drops, ((m * RATE, loud * _plop(rng, pitch), pan) for m in moments))
    echo = in_room(rng, drops, seconds=1.9, wet=0.35, damping_hz=4500)
    air = noise(rng, length, slope(-2.5, above=100))
    return unit(echo) + 0.22 * air


def _plop(rng: Rng, pitch: float) -> Curve:
    """A drop falling into a pool: first the slap, a moment later the bubble it shut in."""
    time = np.arange(round(0.08 * RATE)) / RATE
    glide = pitch * rng.uniform(0.85, 1.15) * (1 + 0.9 * time / 0.02)
    since = time - rng.uniform(0.008, 0.016)
    bubble = np.sin(2 * np.pi * np.cumsum(glide) / RATE) * np.exp(-np.maximum(since, 0) / 0.008)
    bubble *= np.minimum(np.maximum(since, 0) / 0.001, 1.0)
    slap = np.zeros(len(time))
    noise_part = burst(rng, 0.012, attack_s=0.0002)
    slap[: len(noise_part)] = np.convolve(noise_part, np.hanning(7) / 2, "same")
    return np.asarray(bubble + 0.35 * slap)
