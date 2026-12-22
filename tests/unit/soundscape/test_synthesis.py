"""Synthetic sounds are measured for what an ear would notice.

Only the quicker generators run here; ``docs/sounds.md`` says how all of them were compared
with recordings.
"""

from functools import cache

import numpy as np
import pytest
from scipy.ndimage import median_filter
from scipy.signal import welch

from recitara.audio.loudness import event_loudness, integrated_loudness
from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape import REFERENCE_LUFS
from recitara.soundscape.synth import render
from recitara.soundscape.synth.recipes import BEDS, EVENTS

RECIPES = {recipe.id: recipe for recipe in (*BEDS, *EVENTS)}
QUICK_BEDS = ("wind", "light-rain", "crackling-fire", "night-crickets", "clock-ticking")


@cache
def rendered(name: str, variation: int = 0) -> Samples:
    return render(RECIPES[name], variation)


def spectrum(samples: Samples, hertz: float = 8.0) -> tuple[np.ndarray, np.ndarray]:
    frequency, power = welch(samples.mean(axis=1), RATE, nperseg=round(RATE / hertz))
    return frequency, 10 * np.log10(power + 1e-20)


def second_levels(samples: Samples) -> np.ndarray:
    seconds = samples[: len(samples) // RATE * RATE].reshape(-1, RATE * 2)
    return 10 * np.log10(np.mean(np.square(seconds, dtype=np.float64), axis=1) + 1e-12)


@pytest.mark.parametrize("name", QUICK_BEDS)
def test_a_bed_is_a_seamless_circle(name: str) -> None:
    bed = rendered(name)
    steps = np.abs(np.diff(bed, axis=0)).max(axis=1)
    seam = np.abs(bed[0] - bed[-1]).max()
    assert len(bed) >= 30 * RATE
    assert seam <= np.percentile(steps, 99.9)
    assert integrated_loudness(bed, RATE) == pytest.approx(REFERENCE_LUFS, abs=0.5)


@pytest.mark.parametrize("name", [*QUICK_BEDS, *(recipe.id for recipe in EVENTS)])
def test_both_ears_get_something_and_not_the_same(name: str) -> None:
    left, right = rendered(name).T
    balance = 20 * np.log10(np.std(left) / np.std(right))
    assert abs(balance) < 4
    assert -0.4 < np.corrcoef(left, right)[0, 1] < 0.995


@pytest.mark.parametrize("name", [recipe.id for recipe in EVENTS])
def test_an_event_begins_promptly_and_ends_in_silence(name: str) -> None:
    event = rendered(name)
    loud = np.flatnonzero(np.abs(event).max(axis=1) > 0.1 * np.abs(event).max())
    assert loud[0] < 1.5 * RATE
    assert np.abs(event[-RATE // 100 :]).max() < 0.003
    assert event_loudness(event, RATE) == pytest.approx(REFERENCE_LUFS, abs=0.5)


@pytest.mark.parametrize("name", ["wind", "light-rain"])
def test_weather_does_not_hum(name: str) -> None:
    """Loops made of noise can hide a whistle that only shows after a minute."""
    frequency, level = spectrum(rendered(name))
    audible = (frequency > 100) & (frequency < 12_000)
    bump = level - median_filter(level, 25)
    assert bump[audible].max() < 6


def test_wind_comes_in_gusts_and_rain_does_not() -> None:
    assert np.ptp(second_levels(rendered("wind"))) > 6
    assert np.ptp(second_levels(rendered("light-rain"))) < 3


def test_crickets_sing_where_crickets_sing() -> None:
    frequency, level = spectrum(rendered("night-crickets"))
    power = 10 ** (level / 10)
    song = (frequency > 2400) & (frequency < 5400)
    assert power[song].sum() > 0.8 * power[frequency > 100].sum()


def test_a_fire_crackles() -> None:
    """Crackling means rare sharp peaks, which noise does not have (its kurtosis is 3)."""
    mono = rendered("crackling-fire").mean(axis=1)
    assert np.mean(mono**4) / np.mean(mono**2) ** 2 > 20


def test_the_clock_ticks_once_a_second() -> None:
    ticks = np.abs(rendered("clock-ticking")).max(axis=1)
    onsets = np.flatnonzero(ticks > 0.3)
    beats = onsets[np.concatenate(([True], np.diff(onsets) > RATE // 2))]
    assert len(beats) == 40
    assert np.ptp(np.diff(beats)) < 0.03 * RATE


def test_variations_differ_but_repeat_exactly() -> None:
    chains = RECIPES["chains"]
    np.testing.assert_array_equal(render(chains, 1), rendered("chains", 1))
    first, second = rendered("chains", 1)[:RATE], rendered("chains", 2)[:RATE]
    assert abs(np.corrcoef(first[:, 0], second[:, 0])[0, 1]) < 0.5
