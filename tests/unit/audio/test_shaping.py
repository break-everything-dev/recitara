"""Pitch, formants and tempo go where they are told, and nowhere else."""

import numpy as np
import pytest
from synthetic_voice import RATE, formant_shift_semitones, hiss, phrases, silence, vowel

from recitara.audio.pitch import track_pitch
from recitara.audio.shaping import treatment_for
from recitara.audio.treatment import Treatment, treat
from recitara.domain.clip import AudioClip
from recitara.domain.voice import VoiceShaping


def shaped(clip: AudioClip, shaping: VoiceShaping) -> AudioClip:
    return treat(clip, treatment_for(shaping))


def semitones(after: float, before: float) -> float:
    return float(12 * np.log2(after / before))


@pytest.mark.parametrize("hz", [80.0, 130.0, 220.0, 340.0])
def test_pitch_is_measured_correctly_from_deep_men_to_children(hz: float) -> None:
    track = track_pitch(vowel(1.0, hz).samples, RATE)
    assert track.median_hz == pytest.approx(hz, rel=0.01)
    assert track.voiced[20:-20].all()


def test_noise_and_silence_have_no_pitch() -> None:
    sound = np.concatenate([silence(0.3), hiss(0.6, 0.1), silence(0.3)])
    assert track_pitch(sound, RATE).voiced.mean() < 0.05


@pytest.mark.parametrize("hz", [95.0, 210.0])
@pytest.mark.parametrize(
    ("shaping", "pitch", "formants", "length"),
    [
        (VoiceShaping(pitch_semitones=4), 4, 0, 1.0),
        (VoiceShaping(pitch_semitones=-4), -4, 0, 1.0),
        (VoiceShaping(formant_semitones=3), 0, 3, 1.0),
        (VoiceShaping(formant_semitones=-3), 0, -3, 1.0),
        (VoiceShaping(tempo=1.25), 0, 0, 0.8),
        (VoiceShaping(tempo=0.8), 0, 0, 1.25),
        (VoiceShaping(pitch_semitones=5, formant_semitones=3, tempo=1.1), 5, 3, 1 / 1.1),
    ],
)
def test_each_dimension_moves_alone(
    shaping: VoiceShaping, pitch: float, formants: float, length: float, hz: float
) -> None:
    before = vowel(1.2, hz)
    after = shaped(before, shaping)
    moved = semitones(
        track_pitch(after.samples, RATE).median_hz, track_pitch(before.samples, RATE).median_hz
    )
    assert moved == pytest.approx(pitch, abs=0.15)
    assert formant_shift_semitones(before, after) == pytest.approx(formants, abs=0.6)
    assert after.duration_s == pytest.approx(before.duration_s * length, rel=0.01)


def test_a_melody_can_be_laid_over_a_phrase() -> None:
    clip = vowel(4.0, 120)
    bent = treat(
        clip, Treatment(melody=tuple(np.interp(range(201), [0, 60, 140, 200], [-3, 0, 0, 4])))
    )
    melody = track_pitch(bent.samples, RATE)
    start, middle, end = (melody.at(t) for t in (0.1, 2.0, 3.9))
    assert semitones(start, 120) == pytest.approx(-2.75, abs=0.7)
    assert semitones(middle, 120) == pytest.approx(0, abs=0.5)
    assert semitones(end, 120) == pytest.approx(3.7, abs=0.7)
    assert bent.duration_s == pytest.approx(clip.duration_s, abs=0.01)


def test_neutral_shaping_does_not_touch_the_clip() -> None:
    clip = vowel(0.5, 120)
    assert shaped(clip, VoiceShaping()) is clip


def test_a_tiny_change_leaves_the_rest_of_the_waveform_nearly_as_it_was() -> None:
    clip = phrases(0.8, 0.6)
    after = shaped(clip, VoiceShaping(tempo=1.00001))
    error = after.samples[: len(clip.samples)] - clip.samples[: len(after.samples)]
    assert np.sqrt(np.mean(error**2)) < 0.1 * np.sqrt(np.mean(clip.samples**2))


def test_pauses_stay_silent_and_consonants_stay_voiceless() -> None:
    parts = [vowel(0.5, 120).samples, silence(0.3), hiss(0.3, 0.05), silence(0.2)]
    sound = AudioClip(np.concatenate([*parts, vowel(0.5, 120).samples]), RATE)
    after = shaped(sound, VoiceShaping(pitch_semitones=3))
    pause = after.samples[round(0.6 * RATE) : round(0.7 * RATE)]
    assert np.abs(pause).max() < 1e-4
    hissing = track_pitch(after.samples, RATE).hz[round(0.86 / 0.005) : round(1.05 / 0.005)]
    assert (hissing > 0).mean() < 0.1


def test_tremor_shakes_the_pitch_slowly() -> None:
    clip = vowel(3.0, 120)

    def unsteadiness(sound: AudioClip) -> float:
        return float(np.std(np.log2(track_pitch(sound.samples, RATE).hz[40:-40])) * 12)

    old = shaped(clip, VoiceShaping(tremor=0.8))
    assert unsteadiness(old) > unsteadiness(clip) + 0.1
    assert unsteadiness(old) < 1.0, "an old voice, not a siren"


def test_roughness_and_breathiness_add_noise_without_changing_the_note() -> None:
    clip = vowel(1.0, 120)

    def clearness(sound: AudioClip) -> float:
        period = RATE // 120
        middle = sound.samples[RATE // 4 : RATE // 2]
        return max(
            float(np.corrcoef(middle[:-lag], middle[lag:])[0, 1])
            for lag in range(period - 12, period + 13)
        )

    for shaping in (VoiceShaping(roughness=0.6), VoiceShaping(breathiness=0.9)):
        after = shaped(clip, shaping)
        assert clearness(after) < clearness(clip)
        assert track_pitch(after.samples, RATE).median_hz == pytest.approx(120, rel=0.02)


def test_very_short_and_empty_clips_survive_everything() -> None:
    everything = VoiceShaping(
        pitch_semitones=3, formant_semitones=2, tempo=1.2, roughness=0.5, breathiness=0.5, tremor=1
    )
    for count in (0, 1, 50, 900):
        out = shaped(AudioClip(np.zeros(count, dtype=np.float32), RATE), everything)
        assert np.isfinite(out.samples).all()
