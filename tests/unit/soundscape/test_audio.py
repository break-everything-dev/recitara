"""What every prepared sound must be, measured on signals made for the purpose."""

import numpy as np
import pytest
from scipy.signal import welch

from recitara.domain.clip import Samples
from recitara.soundscape.looping import excerpt, layered, recurring, seamless_loop
from recitara.soundscape.loudness import (
    RATE,
    REFERENCE_LUFS,
    integrated_loudness,
    peak_loudness,
)
from recitara.soundscape.prepare import finish_bed, finish_event, widened


def sine(hertz: float, seconds: float, level: float = 1.0) -> Samples:
    time = np.arange(round(seconds * RATE)) / RATE
    tone = level * np.sin(2 * np.pi * hertz * time)
    return np.stack((tone, tone), axis=1).astype(np.float32)


def hiss(seconds: float, level: float = 0.1, seed: int = 1) -> Samples:
    rng = np.random.default_rng(seed)
    return (level * rng.standard_normal((round(seconds * RATE), 2))).astype(np.float32)


def level_db(samples: Samples) -> float:
    return float(10 * np.log10(np.mean(np.square(samples, dtype=np.float64)) + 1e-20))


def largest_step(samples: Samples) -> float:
    return float(np.abs(np.diff(samples, axis=0)).max())


def test_loudness_agrees_with_the_standard() -> None:
    # BS.1770: a 997 Hz sine at full scale in one channel reads -3.01 LKFS.
    left_only = sine(997, 5)
    left_only[:, 1] = 0
    assert integrated_loudness(left_only) == pytest.approx(-3.01, abs=0.05)


def test_silence_between_sounds_does_not_lower_the_loudness() -> None:
    sparse = np.concatenate((sine(997, 2, 0.1), np.zeros((8 * RATE, 2), np.float32)))
    assert integrated_loudness(sparse) == pytest.approx(
        integrated_loudness(sine(997, 2, 0.1)), abs=0.7
    )


def test_a_short_sound_is_not_made_louder_than_a_long_one() -> None:
    """A plain 3 s window would read a 0.4 s knock 9 dB too low, and then boost it by as much."""
    knock = np.concatenate((sine(500, 0.4, 0.1), np.zeros((4 * RATE, 2), np.float32)))
    assert peak_loudness(knock) == pytest.approx(peak_loudness(sine(500, 5, 0.1)), abs=0.5)


@pytest.mark.parametrize("level", [0.001, 0.1, 0.7])
def test_everything_ends_up_equally_loud(level: float) -> None:
    assert integrated_loudness(finish_bed(hiss(12, level))) == pytest.approx(
        REFERENCE_LUFS, abs=0.2
    )
    assert peak_loudness(finish_event(hiss(2, level))) == pytest.approx(REFERENCE_LUFS, abs=0.3)


def test_rumble_is_removed_and_the_rest_is_not() -> None:
    bed = finish_bed(sine(15, 10, 0.5) + sine(300, 10, 0.1))
    hertz, power = welch(bed[:, 0], RATE, nperseg=RATE)
    assert power[hertz == 15] < power[hertz == 300] / 100


def test_a_bed_never_startles() -> None:
    bed = hiss(20, 0.02)
    bed[9 * RATE : 9 * RATE + RATE // 2] += hiss(0.5, 0.8)
    ordinary, shock = slice(2 * RATE, 4 * RATE), slice(9 * RATE, 9 * RATE + RATE // 2)
    assert level_db(bed[shock]) - level_db(bed[ordinary]) > 30
    tamed = finish_bed(bed)
    assert level_db(tamed[shock]) - level_db(tamed[ordinary]) < 5
    assert np.abs(tamed).max() <= 0.9


def test_a_regular_beat_is_not_mistaken_for_a_shock() -> None:
    ticks = hiss(20, 0.0005)
    ticks[RATE // 4 :: RATE] += 0.5
    ticks[RATE // 4 + 9 * RATE] = 0.4
    tamed = finish_bed(ticks)[RATE // 4 :: RATE]
    assert np.abs(tamed).max() < 1.4 * np.abs(tamed).min()


def test_an_event_starts_and_ends_in_silence() -> None:
    event = finish_event(hiss(1.5))
    assert np.abs(event[0]).max() < 0.001
    assert np.abs(event[-1]).max() < 0.001
    assert event.dtype == np.float32


@pytest.mark.parametrize("seconds", [6, 14, 40])
def test_a_recording_loops_without_a_seam(seconds: float) -> None:
    fading = hiss(seconds) * np.linspace(1.0, 0.5, round(seconds * RATE))[:, None]
    loop = seamless_loop(fading.astype(np.float32))
    around = np.concatenate((loop[-RATE:], loop[:RATE]))
    assert largest_step(around) <= largest_step(loop) * 1.05
    assert abs(level_db(loop[-RATE // 4 :]) - level_db(loop[: RATE // 4])) < 1.5


def test_a_tone_keeps_its_level_through_the_crossfade() -> None:
    """Equal-power fades would make a steady tone swell by 3 dB where it overlaps itself."""
    loop = seamless_loop(sine(440, 40, 0.3))
    levels = [level_db(piece) for piece in np.array_split(loop, len(loop) // (RATE // 10))]
    assert max(levels) - min(levels) < 1.0


def test_short_recordings_do_not_repeat_like_clockwork() -> None:
    marked = hiss(15, 0.01)
    marked[7 * RATE : 7 * RATE + 2000] += 0.8
    loop = seamless_loop(marked)
    starts = np.flatnonzero(np.diff((loop[:, 0] > 0.4).astype(int)) == 1)
    calls = starts[np.concatenate(([True], np.diff(starts) > RATE))]
    gaps = np.diff(np.append(calls, calls[0] + len(loop))) / RATE
    assert len(loop) > 30 * RATE
    assert np.ptp(gaps) > 1.0


def test_a_ticking_clock_keeps_its_beat() -> None:
    ticks = np.zeros((6 * RATE, 2), np.float32)
    ticks[RATE // 4 :: RATE] = 0.8
    loop = seamless_loop(ticks, on_the_beat=True)
    beats = np.flatnonzero(np.tile(loop[:, 0], 2) > 0.4)
    assert np.ptp(np.diff(beats)) <= 0.021 * RATE


def test_a_recurring_event_comes_back_irregularly_and_never_cuts_off() -> None:
    call = finish_event(sine(600, 2, 0.3))
    loop = recurring(call, every_s=12, seed=4)
    assert len(loop) == 60 * RATE
    assert largest_step(np.concatenate((loop, loop[:1]))) <= largest_step(call) * 1.5
    active = np.abs(loop).max(axis=1) > 0.02
    share = np.convolve(active, np.ones(RATE // 10), "same")[:: RATE // 10] > 0
    assert 4 <= np.count_nonzero(np.diff(share.astype(int)) == 1) <= 6


def test_the_background_of_a_recording_does_not_switch_on_and_off() -> None:
    call = hiss(6, 0.004)
    call[2 * RATE : 3 * RATE] += sine(600, 1, 0.3)
    loop = recurring(call, every_s=20, seed=4)
    levels = np.array([level_db(piece) for piece in np.array_split(loop, 120)])
    quiet, ordinary = np.percentile(levels, [5, 75])
    assert quiet == pytest.approx(level_db(call[: 2 * RATE]), abs=1.5)
    assert ordinary - quiet < 4


def test_layers_of_different_length_still_loop() -> None:
    both = layered(hiss(20), hiss(13, seed=2))
    assert len(both) == 20 * RATE
    assert abs(level_db(both[: RATE // 2]) - level_db(both[-RATE // 2 :])) < 1.5


def test_a_moment_of_a_bed_rises_and_falls_away() -> None:
    moment = excerpt(hiss(30), length_s=7, seed=3)
    first, middle, last = (level_db(part) for part in np.array_split(moment, 3))
    assert len(moment) == 7 * RATE
    assert middle > first
    assert middle > last
    assert level_db(moment[: RATE // 50]) < middle - 30


def test_mono_becomes_wide_but_folds_back_exactly() -> None:
    mono = hiss(3)[:, 0]
    stereo = widened(mono, width=0.5)
    assert np.corrcoef(stereo.T)[0, 1] < 0.8
    np.testing.assert_allclose(stereo.mean(axis=1), mono, atol=1e-6)


def test_bass_stays_in_the_middle() -> None:
    hum = widened(sine(70, 2)[:, 0] + 0.05 * hiss(2)[:, 0], width=0.6)
    assert np.corrcoef(hum.T)[0, 1] > 0.95
