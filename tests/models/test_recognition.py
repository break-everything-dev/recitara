"""The real recogniser on a real voice. Needs both models on disk; see docs/validation.md."""

import numpy as np
import pytest

from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.paths import models_dir
from recitara.speechtext import to_spoken
from recitara.validation import check_clip, create_recogniser

pytestmark = pytest.mark.models

VOICE = "en_GB-vctk-medium"
TEXT = "Mrs. Umney smiled, and answered: “Sir Simon disappeared suddenly in 1584, sir.”"


@pytest.fixture(scope="module")
def clip() -> AudioClip:
    piper = pytest.importorskip("piper")
    model = models_dir() / f"{VOICE}.onnx"
    if not model.exists():
        pytest.skip(f"{VOICE} is not installed")
    voice = piper.PiperVoice.load(str(model))
    config = piper.SynthesisConfig(speaker_id=40)
    pieces = [chunk.audio_float_array for chunk in voice.synthesize(to_spoken(TEXT), config)]
    return AudioClip(np.concatenate(pieces), voice.config.sample_rate)


def check(sound: AudioClip) -> ClipReport:
    recogniser = create_recogniser()
    if recogniser is None:
        pytest.skip("faster-whisper is not installed")
    return check_clip(
        sound,
        utterance_id="u",
        segment_ids=("s",),
        speaker="narrator",
        expected=TEXT,
        recogniser=recogniser,
        settings=ValidationSettings(),
    )


def test_a_faithful_reading_is_not_rejected(clip: AudioClip) -> None:
    # Piper never says it the same way twice, and now and then 'Umney' is heard as 'Amie'.
    # That deserves a remark, not another recording.
    report = check(clip)
    assert report.verdict is not Verdict.FAIL, report.transcript
    assert report.transcript.match > 0.9


def test_a_truncated_reading_fails(clip: AudioClip) -> None:
    cut = AudioClip(clip.samples[: int(0.7 * len(clip.samples))], clip.sample_rate)
    assert check(cut).verdict is Verdict.FAIL


def test_a_repeated_reading_fails(clip: AudioClip) -> None:
    twice = AudioClip(np.tile(clip.samples, 2), clip.sample_rate)
    assert check(twice).verdict is Verdict.FAIL
