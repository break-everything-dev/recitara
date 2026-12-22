"""Loudness, peaks, limiting and resampling, against the standards and against ffmpeg."""

import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile
from synthetic_voice import RATE, phrases

from recitara.audio.limiter import Limiter
from recitara.audio.loudness import (
    LoudnessMeter,
    event_loudness,
    integrated_loudness,
    k_weighted_power,
    true_peak_dbtp,
)
from recitara.audio.noise import ROOM_TONE_DBFS, room_tone
from recitara.audio.resample import resample, resample_stream
from recitara.audio.rooms import reverberate
from recitara.domain.clip import AudioClip
from recitara.domain.script import Room


def sine(seconds: float, dbfs: float, hz: float = 997.0, rate: int = RATE) -> np.ndarray:
    t = np.arange(round(seconds * rate)) / rate
    return (10 ** (dbfs / 20) * np.sin(2 * np.pi * hz * t)).astype(np.float32)


def stereo(samples: np.ndarray) -> np.ndarray:
    return np.stack([samples, samples], axis=1)


@pytest.mark.parametrize("rate", [16_000, 24_000, 44_100, 48_000, 96_000])
def test_reference_tone_reads_what_the_standard_says(rate: int) -> None:
    assert integrated_loudness(sine(5, 0, rate=rate), rate) == pytest.approx(-3.01, abs=0.1)


def test_gating_ignores_quiet_passages_as_in_ebu_tech_3341_case_3() -> None:
    programme = np.concatenate([sine(10, -36), sine(60, -23), sine(10, -36)])
    assert integrated_loudness(stereo(programme), RATE) == pytest.approx(-23.0, abs=0.1)


def test_silence_is_infinitely_quiet_and_a_short_cry_can_be_measured() -> None:
    assert integrated_loudness(np.zeros(RATE, dtype=np.float32), RATE) == -np.inf
    assert integrated_loudness(sine(0.2, -20), RATE) == pytest.approx(-23.0, abs=0.5)


def test_a_short_sound_is_as_loud_as_a_long_one_of_the_same_strength() -> None:
    knock = np.concatenate([np.zeros(RATE), sine(0.4, -20), np.zeros(4 * RATE)]).astype(np.float32)
    assert event_loudness(knock, RATE) == pytest.approx(event_loudness(sine(6, -20), RATE), abs=0.3)
    assert event_loudness(knock, RATE) == pytest.approx(-23.0, abs=0.3)
    assert event_loudness(np.zeros(RATE, dtype=np.float32), RATE) == -np.inf


def test_the_sounds_and_the_renderer_measure_alike() -> None:
    """Until the sound library uses these functions itself."""
    from recitara.soundscape import loudness as sounds

    sound = np.concatenate([stereo(phrases(0.7, 0.4, 1.3).samples), np.zeros((RATE, 2))])
    sound = sound.astype(np.float32)
    assert integrated_loudness(sound, RATE) == pytest.approx(
        sounds.integrated_loudness(sound), abs=0.05
    )
    assert event_loudness(sound, RATE) == pytest.approx(sounds.peak_loudness(sound), abs=1e-6)
    np.testing.assert_allclose(
        k_weighted_power(sound, RATE), sounds.k_weighted_power(sound), atol=1e-9
    )


def test_true_peak_finds_what_lies_between_the_samples() -> None:
    t = np.arange(RATE)
    between = np.sin(np.pi / 2 * t + np.pi / 4).astype(np.float32)

    assert np.abs(between).max() == pytest.approx(0.707, abs=0.001)
    assert true_peak_dbtp(between) == pytest.approx(0.0, abs=0.15)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
def test_agrees_with_ffmpeg_on_uneven_stereo_speech(tmp_path: Path) -> None:
    voice = phrases(1.1, 0.4, 0.9, 1.6, pause=0.5).samples
    sound = np.concatenate([stereo(voice) * level for level in (0.05, 0.9, 0.3)])
    sound[:, 1] = np.roll(sound[:, 1], 211) * 0.6
    path = tmp_path / "speech.wav"
    soundfile.write(path, sound, RATE, subtype="FLOAT")
    command = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    command += ["-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]
    text = subprocess.run(command, capture_output=True, text=True, check=True).stderr
    loudness = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", text)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", text)[-1])
    assert integrated_loudness(sound, RATE) == pytest.approx(loudness, abs=0.15)
    assert true_peak_dbtp(sound) == pytest.approx(peak, abs=0.2)


def limited(sound: np.ndarray, block: int, **options: float) -> np.ndarray:
    limiter = Limiter(RATE, **options)
    parts = [limiter.process(sound[i : i + block]) for i in range(0, len(sound), block)]
    return np.concatenate([*parts, limiter.finish()])


def test_the_limiter_holds_the_ceiling_whatever_the_block_size() -> None:
    sound = stereo(phrases(0.8, 0.8).samples)
    sound[RATE // 2] = 0.99
    whole = limited(sound, len(sound), gain_db=9, ceiling_dbtp=-3)
    assert len(whole) == len(sound)
    assert true_peak_dbtp(whole) <= -3.0
    for block in (RATE, 4801, 313):
        np.testing.assert_allclose(
            limited(sound, block, gain_db=9, ceiling_dbtp=-3), whole, atol=1e-5
        )


def test_the_limiter_only_applies_gain_when_nothing_is_too_loud() -> None:
    sound = sine(1, -20)
    np.testing.assert_allclose(
        limited(sound, 5000, gain_db=6, ceiling_dbtp=-3), sound * 1.9953, atol=1e-4
    )


@pytest.mark.parametrize(
    ("source", "target"), [(22_050, 48_000), (24_000, 48_000), (48_000, 16_000)]
)
def test_resampling_keeps_a_tone_and_adds_nothing(source: int, target: int) -> None:
    clip = resample(AudioClip(sine(1, -6, hz=3000, rate=source), source), target)
    expected = sine(1, -6, hz=3000, rate=target)
    middle = slice(target // 4, 3 * target // 4)
    np.testing.assert_allclose(clip.samples[middle], expected[middle], atol=2e-4)


def test_downsampling_does_not_fold_the_treble_back() -> None:
    clip = resample(AudioClip(sine(1, 0, hz=11_000), RATE), 16_000)
    assert np.abs(clip.samples[2000:-2000]).max() < 1e-4


@pytest.mark.parametrize("target", [96_000, 88_200, 44_100])
def test_streaming_gives_the_same_samples_as_resampling_at_once(target: int) -> None:
    sound = stereo(phrases(0.5, 0.4).samples)
    whole = resample(AudioClip(sound, RATE), target).samples
    sizes = (7000, 100, 25_000)
    blocks, position = [], 0
    while position < len(sound):
        size = sizes[len(blocks) % 3]
        blocks.append(sound[position : position + size])
        position += size
    streamed = np.concatenate(list(resample_stream(blocks, RATE, target)))
    assert len(streamed) == len(whole)
    np.testing.assert_allclose(streamed, whole, atol=1e-4)


def test_rooms_stay_well_below_the_voice_and_get_longer_with_size() -> None:
    clip = phrases(0.6)
    voice = integrated_loudness(stereo(clip.samples), RATE)
    tails = []
    for room in (Room.SMALL_ROOM, Room.LARGE_ROOM, Room.HALL, Room.CHURCH):
        echo = reverberate(clip, room)
        assert echo is not None
        assert -26 <= integrated_loudness(echo.samples, RATE) - voice <= -17
        assert not np.allclose(echo.samples[:, 0], echo.samples[:, 1])
        tails.append(echo.duration_s)
    assert tails == sorted(tails)
    assert reverberate(clip, Room.NONE) is None


def test_room_tone_is_barely_there_and_loops_without_a_seam() -> None:
    tone = room_tone(RATE, seed=3).samples
    assert 20 * np.log10(np.sqrt(np.mean(tone**2))) == pytest.approx(ROOM_TONE_DBFS, abs=0.1)
    seam = np.abs(np.diff(np.concatenate([tone[-50:], tone[:50]]))).max()
    assert seam <= np.abs(np.diff(tone)).max()


def test_the_meter_does_not_care_how_the_recording_is_cut() -> None:
    sound = phrases(0.9, 0.7, 1.2).samples
    meter = LoudnessMeter(RATE)
    for start in range(0, len(sound), 3331):
        meter.feed(sound[start : start + 3331])
    assert meter.integrated() == pytest.approx(integrated_loudness(sound, RATE), abs=1e-6)
