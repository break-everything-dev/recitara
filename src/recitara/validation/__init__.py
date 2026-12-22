"""Checks the audio against the text."""

from recitara.domain.clip import AudioClip
from recitara.domain.report import (
    ClipReport,
    TranscriptCheck,
    Verdict,
)
from recitara.domain.settings import ValidationSettings
from recitara.ports import Recogniser
from recitara.speechtext import to_spoken
from recitara.validation.audibility import check_audibility, voice_after
from recitara.validation.recogniser import RecogniserError, create_recogniser
from recitara.validation.transcript import check_transcript

__all__ = ["RecogniserError", "check_clip", "create_recogniser"]


def check_clip(
    clip: AudioClip,
    *,
    utterance_id: str,
    segment_ids: tuple[str, ...],
    speaker: str,
    expected: str,
    recogniser: Recogniser | None,
    settings: ValidationSettings,
    language: str = "en",
    quiet: bool = False,
    heading: bool = False,
) -> ClipReport:
    """Test that a clip is audible and says ``expected``.

    ``expected`` may be the text of the page or its spoken form; both come to the same.
    ``quiet`` relaxes the level test for lines that are meant to be whispered. ``heading``
    means what it does for ``to_spoken``: a lone 'I' is then the number one.
    """
    spoken = to_spoken(expected, language=language, heading=heading)
    audibility = check_audibility(clip, spoken, quiet=quiet)
    nothing_there = audibility.silent_share == 1
    if recogniser is None or not settings.enabled or nothing_there:
        transcript = TranscriptCheck(verdict=Verdict.SKIPPED, match=0.0)
    else:
        transcript = _check_words(clip, spoken, recogniser, settings.min_match, language)
    return ClipReport(
        utterance_id=utterance_id,
        segment_ids=segment_ids,
        speaker=speaker,
        expected=expected,
        duration_s=clip.duration_s,
        audibility=audibility,
        transcript=transcript,
    )


def _check_words(
    clip: AudioClip, spoken: str, recogniser: Recogniser, min_match: float, language: str
) -> TranscriptCheck:
    words = recogniser.transcribe(clip, language=language)
    return check_transcript(
        spoken,
        " ".join(word.text for word in words),
        min_match=min_match,
        unheard_s=voice_after(clip, words[-1].end_s) if words else 0.0,
        language=language,
    )
