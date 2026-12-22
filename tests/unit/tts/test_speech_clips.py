import io

import numpy as np
import pytest
import soundfile as sf

from recitara.domain.clip import AudioClip, Samples
from recitara.tts.clips import SpeechError, decode_audio, join, to_clip, trim_silence

RATE = 24000


def tone(seconds: float, level: float = 0.5) -> Samples:
    time = np.arange(int(seconds * RATE)) / RATE
    return (level * np.sin(2 * np.pi * 150 * time)).astype(np.float32)


def silence(seconds: float) -> Samples:
    return np.zeros(int(seconds * RATE), dtype=np.float32)


def test_trims_padding_but_keeps_a_soft_word_ending() -> None:
    hiss = 0.005 * np.random.default_rng(1).standard_normal(int(0.15 * RATE)).astype(np.float32)
    speech = np.concatenate([tone(0.6), hiss])  # a vowel, then an "f" 37 dB below it
    padded = AudioClip(np.concatenate([silence(0.4), speech, silence(0.9)]), RATE)

    trimmed = trim_silence(padded)

    assert len(speech) / RATE < trimmed.duration_s < len(speech) / RATE + 0.2
    assert np.std(trimmed.samples[int(0.7 * RATE) : int(0.75 * RATE)]) > 0.003


def test_pauses_inside_the_speech_are_left_alone() -> None:
    clip = AudioClip(np.concatenate([tone(0.3), silence(1.0), tone(0.3)]), RATE)
    assert trim_silence(clip).duration_s == pytest.approx(1.6, abs=0.02)


def test_edges_fade_so_that_joins_do_not_click() -> None:
    trimmed = trim_silence(AudioClip(tone(0.5) + 0.2, RATE))
    assert abs(trimmed.samples[0]) < 1e-6
    assert abs(trimmed.samples[-1]) < 1e-6


@pytest.mark.parametrize("samples", [silence(0.5), silence(0.0)])
def test_nothing_audible_gives_an_empty_clip(samples: Samples) -> None:
    assert len(trim_silence(AudioClip(samples, RATE)).samples) == 0


def test_integer_stereo_becomes_float_mono() -> None:
    clip = to_clip(np.array([[32767, 32767], [-32767, 0]], dtype=np.int16), RATE)
    assert clip.samples.dtype == np.float32
    np.testing.assert_allclose(clip.samples, [1.0, -0.5], atol=1e-4)


def test_joined_pieces_get_a_short_pause() -> None:
    joined = join([AudioClip(tone(0.5), RATE), AudioClip(tone(0.5), RATE)])
    assert 1.1 < joined.duration_s < 1.3


def test_an_error_page_instead_of_audio_is_explained() -> None:
    with pytest.raises(SpeechError, match="Acme returned something that is not audio"):
        decode_audio(b"<html>Bad gateway</html>", source="Acme")


def test_decodes_a_wav_file() -> None:
    buffer = io.BytesIO()
    sf.write(buffer, tone(0.2), RATE, format="WAV")
    assert decode_audio(buffer.getvalue(), source="Acme").duration_s == pytest.approx(0.2)
