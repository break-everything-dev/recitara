"""Makes endless beds from finite recordings, and beds from single events."""

import numpy as np
import numpy.typing as npt
from scipy.signal import stft

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.prepare import faded_edges

_CROSSFADE_S = 2.0
_BLINK_S = 0.02
_PIECE_S = 7.0
_BED_S = 45.0
_STEP_S = 0.1


def seamless_loop(recording: Samples, *, on_the_beat: bool = False, seed: int = 0) -> Samples:
    """Return a loop of ``recording`` (stereo) with no audible seam.

    Long recordings are used as they are. From a short one, overlapping pieces are strung
    together in a shuffled order until the bed is long enough: a bird that calls every
    fifteen seconds on the dot gives a loop away sooner than any click.

    A clock is different: it must not lose its beat. ``on_the_beat`` promises that the
    recording is a whole number of beats long, and only a blink is crossfaded.
    """
    if on_the_beat:
        return _joined([recording], round(_BLINK_S * RATE))
    fade = round(min(_CROSSFADE_S, len(recording) / RATE / 5) * RATE)
    if len(recording) >= (_BED_S - 10) * RATE:
        return _joined([recording], fade)
    piece = min(round(_PIECE_S * RATE), len(recording) * 2 // 3)
    starts = np.linspace(0, len(recording) - piece, 6).round().astype(int)
    needed = int(np.ceil(_BED_S * RATE / (piece - fade)))
    order = _shuffled(len(starts), needed, np.random.default_rng(seed))
    pieces = [recording[starts[index] : starts[index] + piece] for index in order]
    return _joined(pieces, fade)


def recurring(event: Samples, *, every_s: float, seed: int = 0, length_s: float = 60.0) -> Samples:
    """Return a loop in which ``event`` comes back now and then, never quite the same.

    The faint background of the recording carries on in between. Otherwise one would hear
    it switched on with every call, like a bad telephone line.
    """
    rng = np.random.default_rng(seed)
    loop = _background(event, round(length_s * RATE), rng)
    soft = faded_edges(event, fade_in_s=0.05, fade_out_s=0.4)
    gap = max(every_s, len(event) / RATE + 1.0)
    count = max(1, round(length_s / gap))
    slots = (np.arange(count) + rng.uniform(-0.3, 0.3, count)) * len(loop) / count
    for slot in slots:
        distance = 10 ** (-rng.uniform(0, 6) / 20)
        lean = rng.uniform(-0.35, 0.35)
        balance = np.array([1 - lean, 1 + lean], np.float32) * np.float32(distance)
        frames = (int(slot) + np.arange(len(soft))) % len(loop)
        loop[frames] += soft * balance
    return loop


def _background(event: Samples, length: int, rng: np.random.Generator) -> Samples:
    """Endless noise with the level and colour of the quietest part of a recording."""
    window = 2048
    frames = event[: len(event) // window * window].reshape(-1, window, 2)
    levels = np.sqrt(np.mean(np.square(frames), axis=(1, 2))) if len(frames) else np.zeros(1)
    real = np.flatnonzero(levels > 1e-5)  # digital silence is not background
    real = real[np.argsort(levels[real])[: max(2, len(real) // 10)]]
    if len(real) < 2 or levels[real].max() > 0.1 * levels.max():
        return np.zeros((length, 2), np.float32)
    quietest = frames[real]
    taper = np.hanning(window)[None, :, None]
    power = np.mean(np.abs(np.fft.rfft(quietest * taper, axis=1)) ** 2, axis=(0, 2))
    bins = np.linspace(0, window // 2, length // 2 + 1)
    shape = np.sqrt(np.interp(bins, np.arange(window // 2 + 1), power) / np.sum(taper**2))
    draws = rng.standard_normal((2, length // 2 + 1, 2))
    spectrum = (draws[0] + 1j * draws[1]) * (shape * np.sqrt(length / 2))[:, None]
    return np.fft.irfft(spectrum, length, axis=0).astype(np.float32)


def excerpt(bed: Samples, *, length_s: float, seed: int = 0) -> Samples:
    """Return a stretch of a bed that rises and falls away, to be used as an event."""
    rng = np.random.default_rng(seed)
    start = int(rng.integers(0, len(bed)))
    frames = (start + np.arange(round(length_s * RATE))) % len(bed)
    return faded_edges(bed[frames], fade_in_s=length_s * 0.2, fade_out_s=length_s * 0.4)


def layered(first: Samples, second: Samples) -> Samples:
    """Play two loops of any length together as one loop."""
    length = max(len(first), len(second))
    return _fitted(first, length) + _fitted(second, length)


def _fitted(loop: Samples, length: int) -> Samples:
    """Run a loop for ``length`` samples and lead it back to its start."""
    if len(loop) == length:
        return loop
    fade = round(_CROSSFADE_S * RATE)
    frames = np.arange(length + fade) % len(loop)
    running = loop[frames]
    result = running[:length].copy()
    rising, falling = _crossfade(running[length:], running[:fade])
    result[:fade] = running[:fade] * rising[:, None] + running[length:] * falling[:, None]
    return result


def _joined(pieces: list[Samples], fade: int) -> Samples:
    """Crossfade each piece into the next, and the last into the first."""
    trimmed = [_cut_where_it_matches(a, b, fade) for a, b in _with_next(pieces)]
    total = sum(len(piece) - fade for piece in trimmed)
    loop = np.zeros((total, 2), np.float32)
    position = 0
    for index, piece in enumerate(trimmed):
        shaped = piece.copy()
        tail = trimmed[index - 1][-fade:]
        rising, falling = _crossfade(tail, piece[:fade])
        shaped[:fade] = piece[:fade] * rising[:, None] + tail * falling[:, None]
        loop[position : position + len(piece) - fade] = shaped[: len(piece) - fade]
        position += len(piece) - fade
    return loop


def _with_next(pieces: list[Samples]) -> list[tuple[Samples, Samples]]:
    return list(zip(pieces, pieces[1:] + pieces[:1], strict=True))


def _cut_where_it_matches(piece: Samples, following: Samples, fade: int) -> Samples:
    """Shorten ``piece`` so that its end sounds as much as possible like what follows."""
    slack = min(len(piece) - 2 * fade, len(piece) // 5)
    step = round(_STEP_S * RATE)
    if slack < step or fade < step:
        return piece
    target = _fingerprint(following[:fade])
    ends = range(len(piece) - slack, len(piece) + 1, step)
    differences = [
        float(np.mean(np.abs(_fingerprint(piece[end - fade : end]) - target))) for end in ends
    ]
    return piece[: ends[int(np.argmin(differences))]]


def _fingerprint(samples: Samples) -> npt.NDArray[np.float64]:
    """Level in decibels per octave band and quarter of the stretch."""
    mono = samples.mean(axis=1)
    hertz, _, spectrum = stft(mono, RATE, nperseg=1024, noverlap=0)
    power = np.abs(spectrum) ** 2
    bands = np.digitize(hertz, [90, 180, 360, 720, 1440, 2880, 5760, 11520])
    quarters = np.array_split(np.arange(power.shape[1]), 4)
    table = [[power[bands == b][:, q].mean() for q in quarters] for b in range(1, 9)]
    return np.asarray(10 * np.log10(np.array(table) + 1e-10))


def _crossfade(
    ending: Samples, beginning: Samples
) -> tuple[npt.NDArray[np.float32], npt.NDArray[np.float32]]:
    """Fade curves that keep the level steady however alike the two sounds are.

    Unrelated sounds need equal power, identical ones equal gain. Measuring how alike they
    are and correcting for it avoids both the dip and the bump.
    """
    angle = np.linspace(0, np.pi / 2, len(ending))
    rising, falling = np.sin(angle), np.cos(angle)
    energy = float(np.sqrt(np.sum(np.square(ending)) * np.sum(np.square(beginning))))
    likeness = float(np.sum(ending * beginning)) / energy if energy > 0 else 0.0
    level = np.sqrt(1 + 2 * np.clip(likeness, -0.5, 1.0) * rising * falling)
    return (rising / level).astype(np.float32), (falling / level).astype(np.float32)


def _shuffled(choices: int, count: int, rng: np.random.Generator) -> list[int]:
    """Go through all choices again and again in new orders, never twice in a row."""
    order: list[int] = []
    while len(order) < count:
        deck = [int(i) for i in rng.permutation(choices)]
        if order and deck[0] == order[-1]:
            deck.reverse()
        order += deck
    order = order[:count]
    if order[0] == order[-1] and count > 2:
        order[-1] = next(i for i in range(choices) if i not in (order[0], order[-2]))
    return order
