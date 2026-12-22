"""Directions are audible, believable, and only applied where the engine needs help."""

import numpy as np
import pytest
from synthetic_voice import RATE, formant_shift_semitones, phrases, vowel

from recitara.audio.activity import find_gaps, trim_silence
from recitara.audio.breaths import Breath, add_breaths
from recitara.audio.effects import apply_delivery
from recitara.audio.pitch import track_pitch
from recitara.audio.whisper import whisper
from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.engine import EngineCapabilities

UNABLE = EngineCapabilities()
ABLE = EngineCapabilities(emotion=True, loudness=True, pace=True, vocalisations=True)


def share_above(clip: AudioClip, hz: float) -> float:
    power = np.abs(np.fft.rfft(clip.samples)) ** 2
    return float(power[round(hz * len(clip.samples) / RATE) :].sum() / power.sum())


def test_a_whisper_has_no_voice_but_keeps_the_mouth() -> None:
    clip = vowel(1.0, 130)
    quiet = whisper(clip)
    assert not track_pitch(quiet.samples, RATE).voiced.any()
    assert len(quiet.samples) == len(clip.samples)
    # The mouth opens a little more when whispering, but it is the same vowel.
    assert abs(formant_shift_semitones(clip, quiet)) < 1.6


def test_neutral_delivery_does_not_touch_the_clip() -> None:
    clip = vowel(0.4, 120)
    assert apply_delivery(clip, Delivery(), UNABLE) is clip


@pytest.mark.parametrize(
    "delivery",
    [
        Delivery(loudness=Loudness.WHISPER),
        Delivery(emotion=Emotion.ANGRY, intensity=1),
        Delivery(pace=1.3),
        Delivery(vocalisations=(Vocalisation.PANTING, Vocalisation.MUFFLED)),
    ],
)
def test_an_engine_that_can_do_it_itself_is_left_alone(delivery: Delivery) -> None:
    clip = vowel(0.4, 120)
    assert apply_delivery(clip, delivery, ABLE) is clip
    assert apply_delivery(clip, delivery, UNABLE) is not clip


def test_effort_changes_the_colour_and_not_only_the_level() -> None:
    clip = vowel(1.0, 120)
    share = {
        effort: share_above(apply_delivery(clip, Delivery(loudness=effort), UNABLE), 2000)
        for effort in (Loudness.SOFT, Loudness.NORMAL, Loudness.LOUD, Loudness.SHOUT)
    }
    assert sorted(share.values()) == list(share.values())
    shouted = apply_delivery(clip, Delivery(loudness=Loudness.SHOUT), UNABLE)
    assert track_pitch(shouted.samples, RATE).median_hz > 1.12 * 120


def test_muffled_speech_loses_its_treble() -> None:
    clip = vowel(1.0, 120)
    behind_door = apply_delivery(clip, Delivery(vocalisations=(Vocalisation.MUFFLED,)), UNABLE)
    assert share_above(behind_door, 2000) < 0.3 * share_above(clip, 2000)


def test_breaths_go_around_a_line_and_leave_it_alone() -> None:
    clip = phrases(0.5, 0.7, pause=0.4)
    breath = Breath(inwards=True, duration_s=0.2, level_db=-15)
    out = add_breaths(clip, before=[breath], after=[breath])
    inner = clip.samples[2000:-2000]
    at = int(np.argmax(np.correlate(out.samples, inner, "valid")))
    np.testing.assert_allclose(out.samples[at : at + len(inner)], inner, atol=1e-6)
    for one in (out.samples[: at - 3000], out.samples[at + len(inner) + 3000 :]):
        assert np.abs(one).max() > 0.005, "one hears the breath"


@pytest.mark.parametrize(
    "state", [Vocalisation.PANTING, Vocalisation.SOBBING, Vocalisation.YAWNING]
)
def test_breathless_states_leave_the_voice_itself_alone(state: Vocalisation) -> None:
    """Shaking and hissing scored far worse than a breath before the line."""
    clip = vowel(1.0, 120)
    out = apply_delivery(clip, Delivery(vocalisations=(state,), pace=1.0), UNABLE)
    line = out.samples[-RATE : -RATE // 2]
    assert track_pitch(line, RATE).median_hz == pytest.approx(120, rel=0.02)
    assert out.duration_s > clip.duration_s


def test_a_whisper_is_a_soft_breathy_voice_unless_the_engine_can_whisper() -> None:
    clip = vowel(1.0, 120)
    out = apply_delivery(clip, Delivery(loudness=Loudness.WHISPER), UNABLE)
    voiced = track_pitch(out.samples, RATE).voiced
    assert voiced[20:-20].mean() > 0.9, "still a voice, not a hiss"
    assert share_above(out, 2000) > share_above(clip, 2000), "with breath in it"


@pytest.mark.parametrize("engine_does_the_pace", [True, False])
def test_slowness_does_not_pile_up(engine_does_the_pace: bool) -> None:
    capabilities = EngineCapabilities(pace=engine_does_the_pace)
    gloomy = Delivery(
        pace=0.8,
        emotion=Emotion.SOLEMN,
        intensity=1.0,
        loudness=Loudness.SOFT,
        vocalisations=(Vocalisation.SIGHING,),
    )
    clip = vowel(2.0, 120)
    still = apply_delivery(clip, gloomy.model_copy(update={"vocalisations": ()}), capabilities)
    ours = clip.duration_s / still.duration_s
    total = ours * (gloomy.pace if engine_does_the_pace else 1.0)
    assert total == pytest.approx(0.75, abs=0.01)
    explicit = apply_delivery(clip, Delivery(pace=0.65), EngineCapabilities())
    assert clip.duration_s / explicit.duration_s == pytest.approx(0.65, abs=0.01)


def test_panting_is_quieter_than_the_words() -> None:
    clip = phrases(0.6, 0.6)
    out = apply_delivery(clip, Delivery(vocalisations=(Vocalisation.PANTING,)), UNABLE)
    first_breath = out.samples[: round(0.2 * RATE)]
    assert 0.03 < np.sqrt(np.mean(first_breath**2)) / np.sqrt(np.mean(clip.samples**2)) < 0.4


def test_the_same_direction_always_sounds_the_same() -> None:
    clip = phrases(0.5, 0.5)
    states = (Vocalisation.SOBBING, Vocalisation.HOARSE)
    one, two = (apply_delivery(clip, Delivery(vocalisations=states), UNABLE) for _ in range(2))
    np.testing.assert_array_equal(one.samples, two.samples)


@pytest.mark.parametrize("state", list(Vocalisation))
@pytest.mark.parametrize("effort", list(Loudness))
def test_every_combination_gives_finite_sound_even_for_a_grunt(
    state: Vocalisation, effort: Loudness
) -> None:
    delivery = Delivery(vocalisations=(state,), loudness=effort, emotion=Emotion.AFRAID, pace=1.2)
    out = apply_delivery(vowel(0.12, 110), delivery, UNABLE)
    assert np.isfinite(out.samples).all()
    assert np.abs(out.samples).max() > 0.01


def test_trimming_removes_silence_but_keeps_a_soft_last_consonant() -> None:
    speech = vowel(0.5, 120).samples
    soft = 0.004 * np.random.default_rng(0).standard_normal(round(0.12 * RATE))
    quiet = np.zeros(round(0.7 * RATE))
    clip = AudioClip(np.concatenate([quiet, speech, soft, quiet]).astype(np.float32), RATE)
    trimmed = trim_silence(clip)
    assert trimmed.duration_s == pytest.approx(0.5 + 0.12 + 0.07, abs=0.03)
    assert abs(trimmed.samples[0]) < 1e-4
    assert abs(trimmed.samples[-1]) < 1e-4


def test_a_silent_clip_is_passed_on_for_validation_to_reject() -> None:
    clip = AudioClip(np.zeros(RATE, dtype=np.float32), RATE)
    assert trim_silence(clip) is clip
    assert find_gaps(clip, shortest_s=0.1) == []
