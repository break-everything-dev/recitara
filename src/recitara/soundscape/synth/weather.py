"""Wind, leaves, rain and thunder."""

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
    in_room,
    noise,
    place,
    random_times,
    ring,
    sculpt,
    slope,
    texture,
    unit,
)


def gusts(rng: Rng, length: int, *, strength: float) -> Curve:
    """Wind speed, around 1. Gusts rise faster than they die down."""
    calm = drift(rng, length, 11.0, roughness=0.6)
    lead = drift(rng, length, 4.0, roughness=0.7)
    speed = 1 + strength * (0.6 * calm + 0.4 * np.maximum(lead, 0) ** 1.5 - 0.1)
    return np.maximum(speed, 0.15)


def wind(rng: Rng, *, strength: float = 0.35) -> Samples:
    """Open-air wind: turbulence whose pitch and loudness rise with its speed."""
    length = bed_length(42)
    speed = frames_of(gusts(rng, length, strength=strength))
    hertz = frame_hertz(2048)
    pitch = hertz / (420 * speed)
    body = speed**2.0 / (1 + pitch**1.5)
    for centre, height in ((380, 0.8), (850, 0.8), (1900, 0.3)):
        wander = frames_of(drift(rng, length, 7.0)) * 0.15
        body += height * speed**2.8 * 0.5 * band(centre, 0.9)(hertz / (speed**0.7 * 2**wander))
    body *= 1 / (1 + (190 / hertz) ** 1.3)
    slow = texture(rng, length, 2048, seconds=0.8, octaves=0.9, depth_db=2.4)
    quick = texture(rng, length, 2048, seconds=0.12, octaves=0.35, depth_db=2.0)
    return sculpt(noise(rng, length, slope(-1.5, above=500)), body * slow * quick)


def howling_wind(rng: Rng) -> Samples:
    """Wind forced through gaps: a tone that wakes, climbs and sinks with each gust."""
    length = bed_length(42)
    hertz = frame_hertz(4096)
    speed = np.maximum(gusts(rng, length, strength=0.42), 0.4)
    pace = frames_of(speed)
    response = 0.30 * pace**2 / (1 + (hertz / (300 * pace)) ** 2.0) / (1 + (90 / hertz) ** 2)
    for gap in (360, 540, 820):
        # Each gap has its own share of the wind and sings only when it is strong enough.
        own = np.maximum(speed * (1 + 0.3 * drift(rng, length, 6.0)), 0.1)
        flutter = 1 + 0.006 * drift(rng, length, 0.5)
        pitch = frames_of(gap * own**0.55 * flutter)
        voice = np.clip(frames_of(own) - 0.85, 0, 1.2) ** 1.3 * (400 / gap) ** 0.4
        for harmonic, share in ((1, 1.0), (2, 0.10)):
            detune = hertz / (pitch * harmonic) - (pitch * harmonic) / hertz
            response += 3.4 * share * voice / (1 + (34 * detune) ** 2) ** 0.75
    slow = texture(rng, length, 4096, seconds=0.9, octaves=0.8, depth_db=2.4)
    quick = texture(rng, length, 4096, seconds=0.15, octaves=0.4, depth_db=1.8)
    howl = noise(rng, length, slope(-1.0, above=100))
    return sculpt(howl, response * slow * quick, window=4096)


def rustling_leaves(rng: Rng, *, wind_share: float = 0.3) -> Samples:
    """Leaves in a breeze: thousands of small dry touches, thickening with each gust."""
    length = bed_length(42)
    speed = gusts(rng, length, strength=0.33)
    hertz = frame_hertz(1024)
    pace = frames_of(speed)
    hiss = pace**2.2 * (band(2300, 3.2)(hertz / pace**0.25) + 0.7 * band(900, 2.2)(hertz))
    alive = texture(rng, length, 1024, seconds=0.09, octaves=0.6, depth_db=2.6)
    canopy = unit(sculpt(noise(rng, length, slope(0), togetherness=0.2), hiss * alive, window=1024))
    touches = np.zeros((length, 2), np.float32)
    grains = [_leaf(rng) for _ in range(60)]
    moments = random_times(rng, length, 420, np.maximum(speed - 0.45, 0) ** 2)
    place(
        touches,
        (
            (moment, grains[rng.integers(60)] * rng.lognormal(-0.6, 0.8), rng.uniform(-0.9, 0.9))
            for moment in moments
        ),
    )
    air = unit(wind(rng, strength=0.3))
    return np.asarray(canopy + 0.28 * unit(touches) + wind_share * air)


def _leaf(rng: Rng) -> Curve:
    """One leaf touching another: a papery click with a little body."""
    seconds = rng.uniform(0.004, 0.022)
    touch = burst(rng, seconds, attack_s=rng.uniform(0.0005, 0.004))
    size = len(touch) * 2
    hertz = np.fft.rfftfreq(size, 1 / RATE)
    shape = band(rng.uniform(1100, 5000), 1.6)(np.maximum(hertz, 1))
    grain = np.fft.irfft(np.fft.rfft(touch, size) * shape, size)
    return np.asarray(grain / max(float(np.abs(grain).max()), 1e-9))


def rain(rng: Rng, *, heaviness: float = 0.4) -> Samples:
    """Rain in the open. ``heaviness`` runs from a drizzle (0) to a downpour (1)."""
    length = bed_length(40)
    density = np.maximum(1 + 0.06 * drift(rng, length, 6.0), 0.3)
    hertz = frame_hertz(1024)
    distant = frames_of(density) * (
        band(2600 - 900 * heaviness, 4.2)(hertz)
        + (0.55 - 0.45 * heaviness) * band(8000, 2.4)(hertz)
        + 1.7 * band(420, 3.4)(hertz)
        + 1.5 * band(90, 2.0)(hertz)
    )
    alive = texture(rng, length, 1024, seconds=0.12, octaves=0.5, depth_db=1.6)
    curtain = unit(sculpt(noise(rng, length, slope(0)), distant * alive, window=1024))
    near = np.zeros((length, 2), np.float32)
    drops = [_drop(rng) for _ in range(80)]
    rate = 60 + 900 * heaviness
    place(
        near,
        (
            (moment, drops[rng.integers(80)] * rng.lognormal(-1.0, 0.7), rng.uniform(-1, 1))
            for moment in random_times(rng, length, rate, density)
        ),
    )
    return curtain + (0.8 - 0.3 * heaviness) * unit(near)


def _drop(rng: Rng) -> Curve:
    """One drop: the slap of the impact and, sometimes, the bubble it leaves behind."""
    slap = burst(rng, rng.uniform(0.002, 0.012), attack_s=0.0003)
    slap = np.convolve(slap, np.ones(int(rng.integers(2, 9))), "same")
    drop = np.pad(slap / np.abs(slap).max(), (0, 1400))
    if rng.random() < 0.35:
        pitch = rng.uniform(1400, 5200)
        plink = ring(rng, pitch, rng.uniform(0.003, 0.012), 0.5, 1400 / RATE)
        drop[96 : 96 + 1304] += plink[:1304]
    return drop


def rain_on_window(rng: Rng) -> Samples:
    """Rain from indoors: the storm muffled, single drops ticking against the glass."""
    length = bed_length(40)
    squall = np.maximum(1 + 0.07 * drift(rng, length, 5.0), 0.3)
    hertz = frame_hertz(1024)
    outside = frames_of(squall) * (
        band(560, 3.2)(hertz) + 0.4 * band(2600, 2.8)(hertz) + 1.2 * band(120, 2.2)(hertz)
    )
    alive = texture(rng, length, 1024, seconds=0.2, octaves=0.6, depth_db=1.8)
    muffled = unit(sculpt(noise(rng, length, slope(0)), outside * alive, window=1024))
    glass = np.zeros((length, 2), np.float32)
    taps = [_tap_on_glass(rng) for _ in range(70)]
    place(
        glass,
        (
            (moment, taps[rng.integers(70)] * rng.lognormal(-0.9, 0.8), rng.uniform(-0.6, 0.6))
            for moment in random_times(rng, length, 150, squall**2)
        ),
    )
    pane = in_room(rng, unit(glass), seconds=0.35, wet=0.25, damping_hz=6000)
    return 0.75 * muffled + 0.6 * pane


def _tap_on_glass(rng: Rng) -> Curve:
    """A bright tick, for the pane is hard, and a trace of the pane's own tone."""
    seconds = 0.03
    pitches = rng.uniform(900, 1700) * np.array([1.0, 1.74, 2.61, 3.9])
    tap = ring(rng, pitches, 0.004 / (1 + np.arange(4) * 0.5), 0.5 / (1 + np.arange(4)), seconds)
    tick = burst(rng, rng.uniform(0.0012, 0.006), attack_s=0.0001)
    tick = np.convolve(tick, np.hanning(8) / 2, "same")
    tap[: len(tick)] += 1.3 * tick
    return np.asarray(tap / np.abs(tap).max())


def thunder(rng: Rng, *, distance: float = 0.6) -> Samples:
    """One roll of thunder, from overhead (0) to beyond the hills (1).

    A lightning channel is kilometres long and crooked, so its crack arrives in pieces:
    near parts first and bright, far parts later and dull. Each clap here is a crowd of
    such arrivals.
    """
    seconds = 11 + 4 * distance
    length = bed_length(seconds)
    time = np.arange(length) / RATE
    envelope = np.zeros(length)
    # Overhead, the first crack is all; from afar the parts arrive about equally strong.
    later = 0.15 + 0.6 * distance
    claps = [(0.25, 1.0)] + [
        (rng.uniform(0.6, 0.55 * seconds), later * rng.uniform(0.4, 1.0)) for _ in range(6)
    ]
    for start, power in claps:
        since = np.maximum(time - start, 0.0)
        rise = 0.02 + 0.35 * distance
        fall = rng.uniform(0.5, 1.6)
        envelope += power * (1 - np.exp(-since / rise)) * np.exp(-since / fall) * (since > 0)
    envelope *= np.exp(-time / (seconds * 0.45)) * np.minimum((seconds - time) / 2.5, 1)
    envelope *= np.exp(0.35 * drift(rng, length, 0.6))
    rough = np.exp(0.9 * drift(rng, length, 0.12, roughness=0.9))
    dullness = 260 * (1 - distance) + 130
    hertz = frame_hertz(2048)
    fading = np.maximum(np.exp(-time[::HOP, None] / (2.5 + 2 * distance)), 0.12)
    brightness = dullness * (0.7 + 0.8 * fading)
    response = (envelope * rough)[::HOP, None] / (1 + (hertz / brightness) ** 1.6)
    response /= 1 + (85 / hertz) ** 2.5
    alive = texture(rng, length, 2048, seconds=0.10, octaves=0.8, depth_db=3.5)
    roll = unit(sculpt(noise(rng, length, slope(-1.0, above=120)), response * alive))
    roll = roll + 1.1 * _arrivals(rng, envelope, distance)
    if distance < 0.5:
        roll = roll + (1 - 2 * distance) * 1.1 * _crack(rng, length)
    return in_room(rng, roll, seconds=2.5 + 2 * distance, wet=0.3, damping_hz=900)


def _arrivals(rng: Rng, envelope: Curve, distance: float) -> Samples:
    """Shock waves from single bends of the channel. They give a roll its grain.

    The further they have travelled, the rounder they are.
    """
    length = len(envelope)
    canvas = np.zeros((length, 2), np.float32)
    place(
        canvas,
        (
            (
                moment,
                burst(rng, rng.uniform(0.02, 0.12), attack_s=0.002 + 0.01 * distance)
                * rng.lognormal(-0.7, 0.9)
                * envelope[int(moment)],
                rng.uniform(-0.8, 0.8),
            )
            for moment in random_times(rng, length, 28, envelope)
        ),
    )
    return _dulled(canvas, above=390 - 260 * distance, per_octave=-6 - 5 * distance)


def _crack(rng: Rng, length: int) -> Samples:
    """The tearing sound of a close strike."""
    canvas = np.zeros((length, 2), np.float32)
    moments = 0.22 * RATE + rng.exponential(0.16 * RATE, 260)
    place(
        canvas,
        (
            (
                moment,
                burst(rng, rng.uniform(0.004, 0.05)) * rng.lognormal(-0.5, 0.8),
                rng.uniform(-0.7, 0.7),
            )
            for moment in moments
        ),
    )
    return _dulled(canvas, above=180, per_octave=-6)


def _dulled(sound: Samples, *, above: float, per_octave: float) -> Samples:
    """What the air leaves of a sound: less and less above ``above`` hertz."""
    length = len(sound)
    hertz = np.asarray(np.fft.rfftfreq(length, 1 / RATE), dtype=np.float64)
    softened = np.fft.rfft(sound, axis=0) * slope(per_octave, above=above)(hertz)[:, None]
    return unit(np.fft.irfft(softened, length, axis=0))
