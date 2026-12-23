"""Cutting a line out of its sentence by the times of its phonemes."""

import numpy as np

from recitara.domain.clip import Samples
from recitara.tts.kokoro_model import Spoken, cut_out

RATE = 24000


def noise(seconds: float, level: float) -> Samples:
    return level * np.random.default_rng(3).standard_normal(int(seconds * RATE)).astype(np.float32)


def test_a_breath_taken_for_the_next_words_is_left_out() -> None:
    parts = [
        noise(0.5, 0.2),  # "a", then a pause for "," and the space
        noise(0.2, 0.0001),
        noise(0.4, 0.2),  # "b", the line itself
        noise(0.1, 0.0001),  # "," begins with silence
        noise(0.3, 0.004),  # and ends with a breath
        noise(0.5, 0.2),  # "c"
    ]
    times = np.cumsum([0.0, 0.5, 0.15, 0.05, 0.4, 0.35, 0.05, 0.5])  # a , _ b , _ c
    spoken = Spoken(np.concatenate(parts), (times * RATE).astype(int))

    line = cut_out(spoken, first=3, last=4)

    assert 0.4 * RATE <= len(line) < 0.52 * RATE  # with a little of the pause before it


def test_a_line_without_neighbours_is_kept_whole() -> None:
    sound = noise(0.5, 0.2)
    assert len(cut_out(Spoken(sound, np.array([0, 6000, 12000])), first=0, last=1)) == len(sound)


def test_a_soft_beginning_is_not_taken_for_the_pause_before_it() -> None:
    parts = [
        noise(0.5, 0.2),  # "a", then a pause for "," and the space
        noise(0.2, 0.0001),
        noise(0.05, 0.001),  # the "h" of "he", hardly louder than the pause
        noise(0.4, 0.2),
    ]
    times = np.cumsum([0.0, 0.5, 0.15, 0.05, 0.05])  # a , _ h e
    spoken = Spoken(np.concatenate(parts), (times * RATE).astype(int))

    line = cut_out(spoken, first=3, last=4)

    assert 0.45 * RATE <= len(line) < 0.55 * RATE


def test_a_vowel_that_runs_into_the_line_is_not_heard_before_it() -> None:
    """“No,” he said: the "o" fades into the "h" without a pause."""
    fading = noise(0.2, 0.2) * np.linspace(1, 0.1, int(0.2 * RATE), dtype=np.float32)
    parts = [noise(0.5, 0.2), fading, noise(0.05, 0.02), noise(0.4, 0.2)]
    times = np.cumsum([0.0, 0.5, 0.1, 0.12, 0.4])  # o , _ he
    spoken = Spoken(np.concatenate(parts), (times * RATE).astype(int))

    line = cut_out(spoken, first=3, last=4)

    assert 0.38 * RATE < len(line) < 0.47 * RATE
    assert np.abs(line[:50]).max() < 0.02
