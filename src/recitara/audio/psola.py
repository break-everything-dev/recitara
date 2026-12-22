"""Changes pitch, formants and tempo of a voice independently.

Pitch-synchronous overlap-add: the voice is cut into grains of two periods, one per beat
of the vocal folds, and put together again closer or further apart (pitch), repeating or
skipping some (tempo). Playing the grains faster or slower moves the formants (size of the
speaker). On the clean, single voices we deal with this keeps consonants crisp and sounds
less phasey than a phase vocoder, and it needs nothing but numpy.
"""

from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

import numpy as np

from recitara.audio.pitch import FRAME_STEP_S, Floats, PitchTrack, track_pitch
from recitara.audio.resample import resample_by
from recitara.domain.clip import AudioClip, Samples

Contour = Callable[[Floats], Floats]
"""A factor for each moment in seconds of the source recording."""

_UNVOICED_STEP_S = 0.005
_MAX_DRIFT_S = 0.004
"""Unvoiced sound is copied in one piece until it is this far from where it should be."""
_MAX_FORMANT_DENOMINATOR = 120


@dataclass(frozen=True, slots=True)
class Prosody:
    """What to do to a voice. The default does nothing at all."""

    pitch_semitones: float = 0.0
    formant_semitones: float = 0.0
    tempo: float = 1.0
    pitch_range: float = 1.0
    """Scales the melody around its median: below 1 is flatter, above 1 livelier."""
    jitter: float = 0.0
    """Random variation of each period, as a fraction of its length."""
    subharmonic: float = 0.0
    """How much weaker every second beat of the vocal folds is: the rasp of a rough voice."""
    wobble: Contour | None = None
    """Extra pitch factor over time."""

    @property
    def is_neutral(self) -> bool:
        """Whether applying this would change nothing."""
        return self == Prosody()


@dataclass(frozen=True, slots=True)
class _Mark:
    """The centre of one grain in the source."""

    position: int
    period: int
    voiced: bool


def reshape(clip: AudioClip, prosody: Prosody, *, seed: int = 0) -> AudioClip:
    """Return the mono ``clip`` spoken with a different pitch, throat or speed."""
    if prosody.is_neutral or len(clip.samples) == 0:
        return clip
    rate = clip.sample_rate
    track = track_pitch(clip.samples, rate)
    marks = _place_marks(clip.samples, rate, track)
    if not marks:
        return clip

    # Playing the source faster moves formants and pitch together; the grains then put
    # the pitch, and the duration, back where they belong.
    size = Fraction(2.0 ** (prosody.formant_semitones / 12)).limit_denominator(
        _MAX_FORMANT_DENOMINATOR
    )
    source = resample_by(clip.samples, 1 / size)
    scale = float(size)
    marks = [
        _Mark(round(m.position / scale), max(2, round(m.period / scale)), m.voiced) for m in marks
    ]
    ratios = _pitch_ratios(marks, rate, scale, track, prosody)
    return AudioClip(
        _overlap_add(source, rate, marks, ratios, prosody.tempo / scale, prosody, seed), rate
    )


def _pitch_ratios(
    marks: list[_Mark], rate: int, scale: float, track: PitchTrack, prosody: Prosody
) -> Floats:
    """Return for every mark how much faster the vocal folds should beat."""
    times = np.array([m.position for m in marks]) * scale / rate
    ratios = np.full(len(marks), 2.0 ** (prosody.pitch_semitones / 12) / scale)
    if prosody.wobble is not None:
        ratios = ratios * prosody.wobble(times)
    if prosody.pitch_range != 1.0 and track.median_hz:
        hz = np.array([rate / (m.period * scale) for m in marks])
        ratios = ratios * (hz / track.median_hz) ** (prosody.pitch_range - 1.0)
    return ratios


def _place_marks(samples: Samples, rate: int, track: PitchTrack) -> list[_Mark]:
    """Cover the recording with grain centres: one per period where there is voice."""
    marks: list[_Mark] = []
    filler = max(2, round(_UNVOICED_STEP_S * rate))
    position = 0
    for start, end in _voiced_regions(track, rate, len(samples)):
        voiced = _epochs(samples, rate, track, start, end)
        if not voiced:
            continue
        marks.extend(_Mark(p, filler, False) for p in range(position, voiced[0].position, filler))
        marks.extend(voiced)
        position = voiced[-1].position + voiced[-1].period
    marks.extend(_Mark(p, filler, False) for p in range(position, len(samples), filler))
    return marks


def _voiced_regions(track: PitchTrack, rate: int, length: int) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], track.voiced.astype(int), [0]])))
    step = FRAME_STEP_S * rate
    return [
        (round(a * step), min(round(b * step), length))
        for a, b in zip(edges[::2], edges[1::2], strict=True)
        if b - a >= 4 and round(a * step) < length
    ]


def _epochs(samples: Samples, rate: int, track: PitchTrack, start: int, end: int) -> list[_Mark]:
    """Mark the same point of every period between ``start`` and ``end``."""

    def period_at(position: int) -> int:
        hz = track.at(position / rate) or track.median_hz
        return round(rate / hz)

    middle = (start + end) // 2
    reach = period_at(middle)
    first = max(0, middle - reach)
    middle = first + int(np.argmax(np.abs(samples[first : middle + reach])))
    found = [_Mark(middle, period_at(middle), True)]
    for direction in (1, -1):
        position = middle
        while True:
            period = period_at(position)
            following = _next_epoch(samples, position, period, direction)
            if following is None or not start <= following < end:
                break
            position = following
            found.append(_Mark(position, period, True))
    found.sort(key=lambda mark: mark.position)
    # The distance to the next mark is the true period; the track only approximates it.
    return [
        _Mark(mark.position, following.position - mark.position, True)
        for mark, following in pairwise(found)
    ] + found[-1:]


def _next_epoch(samples: Samples, position: int, period: int, direction: int) -> int | None:
    """Return where the waveform around ``position`` recurs one period away."""
    half, slack = period // 2, max(1, period // 5)
    left = position - half
    target = left + direction * period - slack
    if left < 0 or target < 0:
        return None
    pattern = samples[left : left + 2 * half]
    region = samples[target : target + 2 * half + 2 * slack]
    if len(region) < 2 * half + 2 * slack or len(pattern) < 2 * half:
        return None
    match = np.correlate(region, pattern, "valid")
    energy = np.cumsum(np.concatenate([[0.0], region.astype(np.float64) ** 2]))
    level = np.sqrt(np.maximum(energy[2 * half :] - energy[: -2 * half], 1e-12))
    return target + int(np.argmax(match / level)) + half


def _overlap_add(
    source: Samples,
    rate: int,
    marks: list[_Mark],
    ratios: Floats,
    tempo: float,
    prosody: Prosody,
    seed: int,
) -> Samples:
    random = np.random.default_rng(seed)
    positions = np.array([m.position for m in marks])
    midpoints = (positions[1:] + positions[:-1]) / 2
    length = round(len(source) / tempo)
    out = np.zeros(length + rate // 10, dtype=np.float32)
    drift = _MAX_DRIFT_S * rate
    at = float(positions[0]) / tempo
    unvoiced_from: float | None = None
    beat = 0
    while at < length:
        wanted = at * tempo
        index = int(np.searchsorted(midpoints, wanted))
        mark = marks[index]
        if mark.voiced:
            if beat == 0:
                # Start on the beat, so that the join with the consonant before is exact.
                at = mark.position / tempo
            spacing = mark.period / float(ratios[index])
            gain = np.sqrt(spacing / mark.period)
            if beat % 2:
                gain *= 1.0 - prosody.subharmonic
            if prosody.jitter:
                spacing *= 1.0 + prosody.jitter * float(random.uniform(-1, 1))
            centre, half = mark.position, mark.period
            unvoiced_from = None
            beat += 1
        else:
            spacing, gain, half = float(mark.period), 1.0, mark.period
            expected = None if unvoiced_from is None else unvoiced_from + spacing
            if expected is None or abs(expected - wanted) > drift:
                centre = _align(source, expected, wanted, half, drift)
            else:
                centre = round(expected)
            unvoiced_from = centre
            beat = 0
        _add_grain(out, source, round(at), centre, half, gain)
        at += spacing
    return out[:length]


def _align(source: Samples, expected: float | None, wanted: float, half: int, drift: float) -> int:
    """Return the place near ``wanted`` that best continues what was playing."""
    if expected is None:
        return round(wanted)
    reach = int(drift)
    before = round(expected) - half
    lowest = round(wanted) - half - reach
    if before < 0 or lowest < 0 or lowest + 2 * (half + reach) > len(source):
        return round(wanted)
    pattern = source[before : before + half]
    region = source[lowest : lowest + half + 2 * reach]
    return lowest + int(np.argmax(np.correlate(region, pattern, "valid"))) + half


def _add_grain(out: Samples, source: Samples, at: int, centre: int, half: int, gain: float) -> None:
    start, end = max(-half, -centre, -at), min(half, len(source) - centre, len(out) - at)
    if end <= start:
        return
    window = 0.5 + 0.5 * np.cos(np.pi * np.arange(start, end) / half)
    grain = source[centre + start : centre + end] * window * gain
    out[at + start : at + end] += grain.astype(np.float32)
