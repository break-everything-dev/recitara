"""The melody laid over a take: phrase by phrase, repeatable, and nothing if nothing is asked."""

import numpy as np

from recitara.domain.clip import AudioClip
from recitara.render.melody import draw_melody
from recitara.render.nuance import Nuance

RATE = 48_000


def speech(*phrases_s: float, pause_s: float = 0.3) -> AudioClip:
    parts = []
    for seconds in phrases_s:
        tone = 0.3 * np.sin(2 * np.pi * 120 * np.arange(round(seconds * RATE)) / RATE)
        parts += [tone, np.zeros(round(pause_s * RATE))]
    return AudioClip(np.concatenate(parts[:-1]).astype(np.float32), RATE)


def value(melody: tuple[float, ...], second: float) -> float:
    return melody[round(second / 0.02)]


def test_no_nuance_means_no_melody() -> None:
    assert draw_melody(speech(1.0, 1.0), Nuance()) == ()


def test_the_voice_stays_up_before_every_breath_but_not_at_the_end() -> None:
    clip = speech(2.0, 2.0, 2.0)
    for seed in range(20):
        melody = draw_melody(clip, Nuance(phrasing=1.0, seed=seed))
        middles, ends = (
            (value(melody, 1.0), value(melody, 3.3)),
            (value(melody, 1.95), value(melody, 4.25)),
        )
        assert all(end > middle + 0.8 for middle, end in zip(middles, ends, strict=True))
        assert abs(value(melody, 6.55) - value(melody, 5.7)) < 0.3


def test_a_single_phrase_only_gets_the_ends_it_was_given() -> None:
    melody = draw_melody(speech(3.0), Nuance(start=-3.5, end=4.5, phrasing=1.0, seed=3))
    assert value(melody, 0.0) < -3
    assert abs(value(melody, 1.5)) < 0.6
    assert value(melody, 2.98) > 4


def test_phrases_differ_from_each_other_but_not_from_one_render_to_the_next() -> None:
    clip = speech(1.5, 1.5, 1.5, 1.5)
    one, again = (draw_melody(clip, Nuance(phrasing=1.0, seed=5)) for _ in range(2))
    assert one == again
    assert one != draw_melody(clip, Nuance(phrasing=1.0, seed=6))
    heights = [value(one, 0.75 + 1.8 * n) for n in range(4)]
    assert np.std(heights) > 0.2
