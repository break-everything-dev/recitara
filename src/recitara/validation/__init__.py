"""Checks the audio against the text."""

from functools import partial

from recitara.domain.clip import AudioClip
from recitara.domain.report import (
    ClipReport,
    TranscriptCheck,
    Verdict,
    WordIssue,
    WordIssueKind,
)
from recitara.domain.settings import ValidationSettings
from recitara.ports import Recogniser
from recitara.speechtext import to_spoken, to_words
from recitara.validation.audibility import check_audibility
from recitara.validation.recogniser import RecogniserError, create_recogniser
from recitara.validation.rewrites import doubtful_rewrites
from recitara.validation.timing import listen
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
    rewrites = doubtful_rewrites(expected, spoken, heading=heading)
    if rewrites and transcript.verdict is not Verdict.FAIL:
        # Another take would say the same, so a person has to look at it.
        transcript = transcript.model_copy(update={"verdict": Verdict.WARN})
    return ClipReport(
        utterance_id=utterance_id,
        segment_ids=segment_ids,
        speaker=speaker,
        expected=expected,
        duration_s=clip.duration_s,
        audibility=audibility,
        transcript=transcript,
        rewrites=rewrites,
    )


def _check_words(
    clip: AudioClip, spoken: str, recogniser: Recogniser, min_match: float, language: str
) -> TranscriptCheck:
    heard = listen(clip, recogniser.transcribe(clip, language=language))
    compare = partial(check_transcript, spoken, min_match=min_match, language=language)
    check = compare(heard.text, confidence=heard.confidence)
    surplus = _words_after_the_end(check, len(to_words(spoken, language=language)))
    if surplus and heard.is_impossibly_fast(surplus):
        heard = heard.without_last(surplus)
        check = compare(heard.text, confidence=heard.confidence)
    index = heard.hidden_speech()
    if index is None:
        return check
    # The transcript may look perfect, but there is more in the recording than it says.
    hidden = WordIssue(
        kind=WordIssueKind.EXTRA,
        heard=f"(more than ‘{heard.words[index].text}’)",
        word_index=index,
    )
    return check.model_copy(update={"verdict": Verdict.FAIL, "issues": (*check.issues, hidden)})


def _words_after_the_end(check: TranscriptCheck, end: int) -> int:
    """Return how many words were heard after the last one on the page."""
    return sum(i.kind is WordIssueKind.EXTRA and i.word_index == end for i in check.issues)
