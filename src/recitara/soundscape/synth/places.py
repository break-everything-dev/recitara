"""Rooms, halls, company and ships: the sound of being somewhere."""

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
    sculpt,
    slope,
    stretched,
    texture,
    unit,
    upsampled,
)


def room_tone(rng: Rng, *, size: float = 0.3) -> Samples:
    """The air of an occupied room (0) up to a great stone hall (1). Barely there."""
    length = bed_length(40)
    hertz = frame_hertz(4096)
    breath = frames_of(1 + 0.12 * drift(rng, length, 9.0))
    response = breath / (1 + (hertz / (150 + 60 * size)) ** 1.25)
    for _ in range(5):
        # Standing waves: larger rooms resonate lower and more softly.
        mode = rng.uniform(70, 190) / (0.6 + size)
        response += breath * (0.5 - 0.25 * size) * band(mode, 0.12)(hertz)
    response += size * 0.10 * band(620, 2.4)(hertz)
    alive = texture(rng, length, 4096, seconds=1.2, octaves=0.8, depth_db=1.5)
    togetherness = 0.6 - 0.4 * size
    source = noise(rng, length, slope(-1.0, above=60), togetherness=togetherness)
    return sculpt(source, response * alive, window=4096)


def draught(rng: Rng) -> Samples:
    """Air finding its way through old walls: a low sigh and a breath that is almost a note.

    Indoors one does not hear the wind itself, only what it does to gaps and passages.
    """
    length = bed_length(56)
    hertz = frame_hertz(4096)
    gust = np.exp(0.55 * drift(rng, length, 9.0, roughness=0.45))
    low = frames_of(gust) / (1 + (hertz / 170) ** 1.7)
    response = low * (1 + 1.2 * band(rng.uniform(95, 130), 0.7)(hertz))
    for pitch, narrow in ((rng.uniform(290, 340), 5.0), (rng.uniform(470, 560), 7.0)):
        # Each gap has its own note, which rises a little as the wind presses harder.
        press = drift(rng, length, 7.0, roughness=0.4)
        note = frames_of(pitch * 2 ** (0.13 * press))
        voice = frames_of(np.maximum(press + 0.7, 0) ** 1.6)
        response += 0.28 * voice / np.sqrt(1 + (narrow * (hertz / note - note / hertz)) ** 2)
    alive = texture(rng, length, 4096, seconds=0.35, octaves=0.6, depth_db=2.0)
    source = noise(rng, length, slope(-0.5, above=100), togetherness=0.5)
    passage = sculpt(source, response * alive, window=4096)
    return in_room(rng, unit(passage), seconds=1.8, wet=0.35, damping_hz=900)


def crowd_murmur(rng: Rng, *, speakers: int = 28) -> Samples:
    """A room full of talk without a single word in it.

    Each speaker hums a wandering pitch through random vowels at the pace of speech, with a
    hiss now and then where a consonant might be. There is no language behind it, so there
    is nothing to understand, however hard one listens.
    """
    length = bed_length(32)
    room = np.zeros((length, 2), np.float32)
    for _ in range(speakers):
        voice = _babbler(rng, length)
        pan = rng.uniform(-0.9, 0.9)
        far = rng.uniform(0.35, 1.0)
        place(room, [(0.0, voice * far, pan)])
    hertz = np.fft.rfftfreq(length, 1 / RATE)
    muffle = 1 / (1 + (hertz / 3000) ** 2)
    dull = np.fft.irfft(np.fft.rfft(room, axis=0) * muffle[:, None], length, axis=0)
    hall = in_room(rng, unit(dull), seconds=1.3, wet=0.6, damping_hz=2600)
    return hall + 0.10 * noise(rng, length, slope(-4, above=250))


_VOWELS = np.array(
    [[730, 1090, 2440], [530, 1840, 2480], [390, 1990, 2550], [570, 840, 2410], [440, 1020, 2240]]
)


def _babbler(rng: Rng, length: int) -> Curve:
    """One speaker, built from harmonics at a low rate, for the bass and middle only."""
    rate = 12_000
    points = length * rate // RATE
    seconds = length / RATE
    male = rng.random() < 0.6
    base = rng.uniform(95, 135) if male else rng.uniform(170, 230)
    syllables = round(seconds * rng.uniform(3.6, 5.2))
    vowels = _VOWELS[rng.integers(0, len(_VOWELS), syllables)] * (1.0 if male else 1.16)
    vowels = vowels * rng.uniform(0.94, 1.06, vowels.shape)
    control = round(seconds * 100)
    beats = np.arange(control) * syllables / control
    formants = np.stack([_glide(vowels[:, k], beats) for k in range(3)])
    stress = rng.lognormal(-0.2, 0.5, syllables)
    phrases = drift(rng, control, control / RATE / 5.0) > -0.25
    open_mouth = np.sin(np.pi * (beats % 1)) ** 0.8 * _glide(stress, beats)
    loud = np.convolve(np.tile(open_mouth * phrases, 3), np.hanning(9) / 4.5, "same")
    loud = loud[control : 2 * control]
    melody = base * np.exp(0.20 * _wander(rng, control, seconds) - 0.05 * (beats % 9) / 9)
    turns = np.cumsum(stretched(melody, points)) / rate
    # A whole number of glottal pulses, so that the circle closes without a click.
    turns *= round(turns[-1]) / turns[-1]
    angle = 2 * np.pi * turns
    moments = np.arange(points) * control / points
    beats_at = np.arange(control)
    voice = np.zeros(points)
    for harmonic in range(1, 26):
        pitch = melody * harmonic
        gain = np.zeros(control)
        for k, (width, weight) in enumerate(((90, 1.0), (120, 0.7), (180, 0.45))):
            gain += weight / (1 + ((pitch - formants[k]) / width) ** 2)
        gain += 0.35 if harmonic < 3 else 0.0  # the chest
        gain = np.where(pitch < rate * 0.45, gain * loud / harmonic**0.25, 0.0)
        voice += np.interp(moments, beats_at, gain, period=control) * np.sin(angle * harmonic)
    hisses = np.where(rng.random(syllables) < 0.4, rng.lognormal(-0.3, 0.6, syllables), 0.0)
    closing = np.maximum(np.sin(np.pi * ((beats + 0.45) % 1)), 0) ** 8 * hisses[beats.astype(int)]
    breath = rng.standard_normal(points) * np.interp(
        moments, beats_at, closing * phrases, period=control
    )
    tilt = np.fft.rfftfreq(points, 1 / rate) / 3500
    voice += 0.16 * np.fft.irfft(np.fft.rfft(breath) * tilt**2 / (1 + tilt**4), points)
    return upsampled(voice, length)


def _glide(targets: Curve, beats: Curve) -> Curve:
    """Move smoothly from each syllable's target to the next, around the circle."""
    index = beats.astype(int) % len(targets)
    share = np.clip((beats % 1 - 0.6) / 0.4, 0, 1)
    share = share * share * (3 - 2 * share)
    return np.asarray(targets[index] * (1 - share) + targets[(index + 1) % len(targets)] * share)


def _wander(rng: Rng, points: int, seconds: float) -> Curve:
    knots = rng.standard_normal(max(8, round(seconds * 1.7)))
    return stretched(knots, points)


def ship_creaking(rng: Rng) -> Samples:
    """Below deck: timbers working as the hull rolls, water moving along the planks."""
    length = bed_length(49)
    time = np.arange(length) / RATE
    rolls = round(length / RATE / 7.0)
    roll = np.sin(2 * np.pi * rolls * time / (length / RATE) + 0.5 * drift(rng, length, 12.0))
    timbers = np.zeros((length, 2), np.float32)
    # Wood complains while it is being bent, which is when the roll is fastest.
    bending = np.maximum(np.abs(np.gradient(roll) * RATE) / 0.9 - 0.45, 0) ** 1.5
    grains = [
        (
            moment,
            timber(rng, seconds=rng.uniform(0.4, 1.5)) * rng.lognormal(-0.8, 0.5),
            rng.uniform(-0.8, 0.8),
        )
        for moment in random_times(rng, length, 0.8, bending)
    ]
    place(timbers, grains)
    hold = in_room(rng, unit(timbers), seconds=0.7, wet=0.3, damping_hz=4000)
    hertz = frame_hertz(2048)
    lapping = np.maximum(
        1 + 0.35 * roll[::HOP, None] + 0.18 * frames_of(drift(rng, length, 1.5)), 0.3
    )
    wash = lapping**1.3 * (1 / (1 + (hertz / 240) ** 1.4) + 0.10 * band(900, 2.4)(hertz))
    alive = texture(rng, length, 2048, seconds=0.12, octaves=0.5, depth_db=2.6)
    water = unit(sculpt(noise(rng, length, slope(-0.5, above=90)), wash * alive))
    return 0.35 * hold + 0.8 * water
