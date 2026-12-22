"""The whole check of one clip, and who does the listening."""

from collections.abc import Sequence

import numpy as np
import pytest

from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.ports import HeardWord, Recogniser
from recitara.validation import RecogniserError, check_clip, create_recogniser

TEXT = "Mr. Otis was awakened at 1 o'clock by a curious noise."
RATE = 16_000


class Hears:
    """Always hears the same words, evenly spread over the clip."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.asked = 0

    @property
    def name(self) -> str:
        return "test:fixed"

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        self.asked += 1
        words = self.text.split()
        step = clip.duration_s / max(1, len(words))
        return [HeardWord(word, n * step, (n + 1) * step) for n, word in enumerate(words)]


def clip(level: float = 0.2) -> AudioClip:
    t = np.arange(int(3.2 * RATE)) / RATE
    syllables = np.clip(np.sin(2 * np.pi * 4 * t), 0.001, 1)
    return AudioClip((level * np.sign(np.sin(800 * t)) * syllables).astype(np.float32), RATE)


def check(recogniser: Recogniser | None, sound: AudioClip | None = None) -> ClipReport:
    return check_clip(
        sound or clip(),
        utterance_id="u1",
        segment_ids=("c1-p1-s1",),
        speaker="narrator",
        expected=TEXT,
        recogniser=recogniser,
        settings=ValidationSettings(),
    )


def test_a_good_clip_passes_both_checks() -> None:
    report = check(Hears("Mister Otis was awakened at one o'clock by a curious noise."))
    assert report.verdict is Verdict.PASS
    assert report.expected == TEXT
    assert report.duration_s == pytest.approx(3.2)


def test_without_a_recogniser_only_the_sound_is_judged_and_the_report_says_so() -> None:
    report = check(None)
    assert report.transcript.verdict is Verdict.SKIPPED
    assert report.verdict is Verdict.PASS


def test_silence_is_not_worth_transcribing() -> None:
    recogniser = Hears(TEXT)
    report = check(recogniser, clip(level=0))
    assert report.verdict is Verdict.FAIL
    assert recogniser.asked == 0


def test_a_numbered_heading_is_checked_as_it_is_read() -> None:
    report = check_clip(
        AudioClip(clip().samples[: RATE // 2], RATE),
        utterance_id="u1",
        segment_ids=("c1-p0-s1",),
        speaker="narrator",
        expected="I",
        recogniser=Hears("One."),
        settings=ValidationSettings(),
        heading=True,
    )
    assert report.verdict is Verdict.PASS
    assert report.expected == "I"


def test_recognisers_are_chosen_by_name() -> None:
    pytest.importorskip("faster_whisper")
    names = {
        name: recogniser.name if (recogniser := create_recogniser(name)) else None
        for name in ("auto", "small.en", "faster-whisper:distil-large-v3", "none")
    }
    assert names == {
        "auto": "faster-whisper:base.en",
        "small.en": "faster-whisper:small.en",
        "faster-whisper:distil-large-v3": "faster-whisper:distil-large-v3",
        "none": None,
    }
    with pytest.raises(RecogniserError, match="Unknown recogniser 'siri'"):
        create_recogniser("siri:large")
