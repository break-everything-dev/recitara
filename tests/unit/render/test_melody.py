"""The melody laid over a take: phrase by phrase, repeatable, and nothing if nothing is asked."""

import numpy as np

from recitara.domain.clip import AudioClip
from recitara.render.melody import draw_melody
from recitara.render.nuance import Nuance

RATE = 48_000


def speech(*phrases_s: float, fall: float = -6.0, pause_s: float = 0.3) -> AudioClip:
    """A voice that falls by the same amount in every phrase, as engines do."""
    parts = []
    for seconds in phrases_s:
        place = np.arange(round(seconds * RATE)) / (seconds * RATE)
        phase = np.cumsum(140 * 2 ** (fall * place / 12)) / RATE
        voice = sum(np.sin(2 * np.pi * n * phase) / n for n in range(1, 9))
        parts += [0.15 * voice, np.zeros(round(pause_s * RATE))]
    return AudioClip(np.concatenate(parts[:-1]).astype(np.float32), RATE)


def value(melody: tuple[float, ...], second: float) -> float:
    return melody[round(second / 0.02)]


def test_no_nuance_means_no_melody() -> None:
    assert draw_melody(speech(1.0, 1.0), Nuance()) == ()


def test_phrases_fall_less_and_less_evenly_than_before() -> None:
    clip = speech(2.0, 2.0, 2.0, 2.0)
    falls = []
    for seed in range(40):
        melody = draw_melody(clip, Nuance(phrasing=0.9, ending=0.9, seed=seed))
        falls += [
            -6 + value(melody, 2.3 * n + 1.95) - value(melody, 2.3 * n + 0.05) for n in range(3)
        ]
    assert -4.5 < np.mean(falls) < -1.5
    assert 2 < np.std(falls) < 5


def test_what_a_phrase_does_by_itself_counts() -> None:
    """A phrase that already stays up needs no lift."""
    nuance = Nuance(phrasing=0.9, ending=0.9, fall=(0.0, 0.0), seed=1)
    falling, level = (value(draw_melody(speech(3.0, fall=f), nuance), 2.98) for f in (-6.0, 0.0))
    assert falling > 4
    assert abs(level) < 0.5


def test_the_last_phrase_is_left_alone_if_the_paragraph_ends_there() -> None:
    melody = draw_melody(speech(2.0, 2.0), Nuance(phrasing=0.9, ending=0.0, seed=2))
    assert value(melody, 4.28) == value(melody, 4.25)
    assert abs(value(melody, 4.28)) < 0.2


def test_a_resumed_sentence_starts_low() -> None:
    melody = draw_melody(speech(3.0), Nuance(start=-3.5))
    assert value(melody, 0.0) < -2.8
    assert abs(value(melody, 1.5)) < 0.1


def test_the_curve_stays_within_reason() -> None:
    clip = speech(1.0, 1.0, 1.0, fall=-15.0)
    for seed in range(30):
        melody = draw_melody(clip, Nuance(phrasing=1.0, ending=1.0, seed=seed))
        assert -4 <= min(melody) <= max(melody) <= 8


def test_phrases_differ_from_each_other_but_not_from_one_render_to_the_next() -> None:
    clip = speech(1.5, 1.5, 1.5, 1.5)
    one, again = (draw_melody(clip, Nuance(phrasing=1.0, seed=5)) for _ in range(2))
    assert one == again
    assert one != draw_melody(clip, Nuance(phrasing=1.0, seed=6))
    heights = [value(one, 0.75 + 1.8 * n) for n in range(4)]
    assert np.std(heights) > 0.2
