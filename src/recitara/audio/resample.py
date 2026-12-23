"""The one resampler, used wherever the sample rate changes.

A long Kaiser-windowed polyphase filter: flat to 90 % of the narrower band and more than
90 dB down beyond it, so nothing downstream has to wonder whether a rate change was heard.
"""

import math
from collections.abc import Iterable, Iterator
from fractions import Fraction
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.signal import firwin, resample_poly

from recitara.domain.clip import AudioClip, Samples

WORKING_RATE = 48_000
"""Everything is mixed at this rate."""

_ZERO_CROSSINGS = 48
_KAISER_BETA = 9.0
_STREAM_CONTEXT_S = 0.02


def resample(clip: AudioClip, rate: int) -> AudioClip:
    """Return ``clip`` at ``rate``; the same object if it already is."""
    if clip.sample_rate == rate:
        return clip
    return AudioClip(resample_by(clip.samples, Fraction(rate, clip.sample_rate)), rate)


def resample_by(samples: Samples, ratio: Fraction) -> Samples:
    """Return ``samples`` with ``ratio`` times as many of them."""
    if ratio == 1 or len(samples) == 0:
        return samples
    up, down = ratio.numerator, ratio.denominator
    window: Any = _filter(up, down)  # the type hints of SciPy 1.17 know no ready-made filters
    out = resample_poly(samples, up, down, axis=0, window=window)
    return np.asarray(out, dtype=np.float32)


def resample_stream(
    blocks: Iterable[Samples], source_rate: int, target_rate: int
) -> Iterator[Samples]:
    """Resample a recording that is too long for memory, block by block.

    The result is the same as resampling it in one go: every block is filtered together
    with enough of its neighbours to fill the filter.
    """
    ratio = Fraction(target_rate, source_rate)
    if ratio == 1:
        yield from blocks
        return
    step = ratio.denominator
    context = math.ceil(_STREAM_CONTEXT_S * source_rate / step) * step
    held: Samples | None = None
    lead = 0
    for block in blocks:
        held = block if held is None else np.concatenate([held, block])
        usable = (len(held) - lead - context) // step * step
        if usable <= 0:
            continue
        yield _cut(resample_by(held, ratio), lead, lead + usable, ratio)
        keep_from = max(0, lead + usable - context)
        held, lead = held[keep_from:], lead + usable - keep_from
    if held is not None and len(held) > lead:
        yield _cut(resample_by(held, ratio), lead, len(held), ratio)


def _cut(samples: Samples, start: int, end: int, ratio: Fraction) -> Samples:
    return samples[int(start * ratio) : math.ceil(end * ratio)]


@lru_cache(maxsize=32)
def _filter(up: int, down: int) -> npt.NDArray[np.float32]:
    widest = max(up, down)
    taps = firwin(2 * _ZERO_CROSSINGS * widest + 1, 0.95 / widest, window=("kaiser", _KAISER_BETA))
    return np.asarray(taps, dtype=np.float32)
