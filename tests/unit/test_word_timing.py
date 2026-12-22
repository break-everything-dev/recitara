"""The clock against the transcript: hidden repeats and invented words.

The timings are Whisper's own, for clips of The Canterville Ghost.
"""

from collections.abc import Sequence

import numpy as np

from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.ports import HeardWord
from recitara.validation import check_clip

RATE = 16_000
TEXT = "Why, even babies know how to do that, and they are not very clever."
SPOKEN = [
    ("Why,", 0.0, 0.16), ("even", 0.34, 0.52), ("babies", 0.52, 0.7), ("know", 0.7, 0.98),
    ("how", 0.98, 1.12), ("to", 1.12, 1.24), ("do", 1.24, 1.36), ("that,", 1.36, 1.58),
    ("and", 1.88, 2.06), ("they", 2.06, 2.16), ("are", 2.16, 2.22), ("not", 2.22, 2.38),
    ("very", 2.38, 2.56), ("clever.", 2.56, 2.82),
]  # fmt: skip


class Replay:
    """Answers with a recorded transcript."""

    name = "test:replay"

    def __init__(self, words: Sequence[tuple[str, float, float]]) -> None:
        self._words = [HeardWord(*word) for word in words]

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        return self._words


def voice_until(seconds: float, total: float | None = None) -> AudioClip:
    """Return a buzzing voice of so many seconds, followed by silence."""
    t = np.arange(int((total or seconds) * RATE)) / RATE
    rhythm = 0.55 + 0.45 * np.sin(2 * np.pi * 4 * t)
    samples = 0.2 * np.sign(np.sin(800 * t)) * rhythm * (t < seconds)
    return AudioClip(samples.astype(np.float32), RATE)


def check(clip: AudioClip, words: Sequence[tuple[str, float, float]]) -> ClipReport:
    return check_clip(
        clip,
        utterance_id="u",
        segment_ids=("s",),
        speaker="x",
        expected=TEXT,
        recogniser=Replay(words),
        settings=ValidationSettings(),
    )


def shifted(start: int, by: float) -> list[tuple[str, float, float]]:
    """Return the words with a pause of ``by`` seconds swallowed by the one before ``start``."""
    text, begin, end = SPOKEN[start - 1]
    later = [(t, s + by, e + by) for t, s, e in SPOKEN[start:]]
    return [*SPOKEN[: start - 1], (text, begin, end + by), *later]


def test_a_clean_reading_passes() -> None:
    assert check(voice_until(2.82), SPOKEN).verdict is Verdict.PASS


def test_a_repeat_that_the_recogniser_keeps_to_itself_is_noticed() -> None:
    report = check(voice_until(3.92), shifted(12, by=1.1))
    assert report.transcript.match == 1
    assert report.verdict is Verdict.FAIL
    assert report.transcript.issues[-1].heard == "(more than ‘not’)"


def test_a_long_pause_inside_a_word_is_no_repeat() -> None:
    clip = voice_until(3.92)
    clip.samples[int(2.4 * RATE) : int(3.4 * RATE)] = 0
    assert check(clip, shifted(12, by=1.1)).transcript.verdict is Verdict.PASS


def test_babble_after_the_last_word_is_noticed() -> None:
    assert check(voice_until(5.0), SPOKEN).verdict is Verdict.FAIL


def test_words_invented_after_the_voice_has_stopped_are_ignored() -> None:
    epilogue = [("Thank", 3.0, 3.1), ("you.", 3.1, 3.3)]
    report = check(voice_until(2.82, total=3.4), [*SPOKEN, *epilogue])
    assert report.verdict is Verdict.PASS
    assert report.transcript.heard.endswith("clever.")


def test_a_babbling_recogniser_is_not_mistaken_for_a_babbling_voice() -> None:
    loop = [
        ("going", 2.82, 2.82), ("to", 2.82, 2.82), ("be", 2.82, 2.82), ("going", 2.82, 2.82),
        ("to", 2.82, 3.04), ("the", 3.04, 3.04), ("next", 3.04, 3.04), ("few", 3.04, 3.14),
    ]  # fmt: skip
    assert check(voice_until(3.2), [*SPOKEN, *loop]).verdict is Verdict.PASS


def test_words_invented_to_complete_a_line_do_not_hide_that_it_was_cut_off() -> None:
    cut = [*SPOKEN[:12], ("very", 2.5, 2.5), ("clever.", 2.5, 2.5)]
    assert check(voice_until(2.38, total=2.5), cut).verdict is Verdict.FAIL
