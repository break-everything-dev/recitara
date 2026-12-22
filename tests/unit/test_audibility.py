"""Is there a clear voice? Judged on a buzz with the rhythm of speech."""

from collections.abc import Callable

import numpy as np
import pytest

from recitara.domain.clip import AudioClip, Samples
from recitara.domain.report import AudibilityCheck, Verdict
from recitara.validation.audibility import check_audibility

RATE = 16_000
TEXT = "We have not cared to live in the place ourselves, said Lord Canterville."


def speech(seconds: float = 4.5, level: float = 0.2) -> Samples:
    """Return four syllables a second of a 120 Hz voice."""
    t = np.arange(int(seconds * RATE)) / RATE
    buzz = sum(np.sin(2 * np.pi * 120 * n * t) / n for n in range(1, 12))
    syllables = np.clip(np.sin(2 * np.pi * 4 * t), 0.001, 1) ** 0.5
    return (level * buzz * syllables).astype(np.float32)


def check(samples: Samples, text: str = TEXT, *, quiet: bool = False) -> AudibilityCheck:
    return check_audibility(AudioClip(samples, RATE), text, quiet=quiet)


def test_an_ordinary_recording_passes() -> None:
    result = check(speech())
    assert result.verdict is Verdict.PASS
    assert result.problems == ()
    assert -25 < result.loudness_db < -10
    assert 100 < result.words_per_minute < 250


@pytest.mark.parametrize(
    ("damage", "complaint"),
    [
        (lambda x: x * 0, "silent"),
        (lambda x: x[:0], "empty"),
        (lambda x: x * 0.02, "faint"),
        (lambda x: np.clip(x * 8, -1, 1), "distorted"),
        (lambda x: np.where(np.arange(len(x)) == 99, np.nan, x).astype(np.float32), "invalid"),
        (lambda x: np.insert(x, len(x) // 2, np.zeros(3 * RATE)), "gap of 3."),
        (lambda x: x[: RATE // 2], "too short"),
        (lambda x: np.tile(x, 5), "too long"),
        (lambda x: x + 0.3, "off centre"),
        (
            lambda x: np.random.default_rng(1).normal(0, 0.05, len(x)).astype(np.float32),
            "steady noise",
        ),
    ],
)
def test_damage_is_named(damage: Callable[[Samples], Samples], complaint: str) -> None:
    result = check(damage(speech()))
    assert result.verdict is Verdict.FAIL
    assert complaint in " ".join(result.problems)


def test_a_whisper_is_faint_only_when_nobody_asked_for_one() -> None:
    murmur = speech(level=0.006)
    assert check(murmur).verdict is Verdict.FAIL
    assert check(murmur, quiet=True).verdict is Verdict.PASS


def test_silence_around_the_voice_is_no_gap() -> None:
    padded = np.concatenate([np.zeros(3 * RATE), speech(), np.zeros(3 * RATE)]).astype(np.float32)
    result = check(padded)
    assert result.verdict is Verdict.PASS
    assert result.longest_silence_s < 1
    assert result.silent_share > 0.5


@pytest.mark.parametrize("seconds", [0.25, 0.5, 1.2])
def test_one_word_lines_may_be_quick_or_drawn_out(seconds: float) -> None:
    assert check(speech(seconds), "Oh!").verdict is Verdict.PASS


def test_a_word_that_all_but_vanishes_is_recorded_again() -> None:
    result = check(speech(0.13, level=0.012), "BY")
    assert result.verdict is Verdict.FAIL
    assert "faint" in " ".join(result.problems)
    assert check(speech(0.4, level=0.01), "BY").verdict is Verdict.FAIL


def test_a_slow_old_and_a_hasty_young_reader_both_pass() -> None:
    assert check(speech(9), TEXT).verdict is Verdict.PASS
    assert check(speech(2.6), TEXT).verdict is Verdict.PASS


def test_stereo_is_judged_like_mono() -> None:
    mono = speech()
    assert check(np.stack([mono, mono], axis=1)) == check(mono)
