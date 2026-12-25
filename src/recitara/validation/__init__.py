"""Checks the audio against the text."""

from collections.abc import Callable, Sequence
from functools import partial

from recitara.domain.clip import AudioClip
from recitara.domain.report import (
    ClipReport,
    TranscriptCheck,
    Verdict,
    WordCheck,
    WordIssue,
    WordIssueKind,
)
from recitara.domain.settings import ValidationSettings
from recitara.ports import Recogniser, SaidAs
from recitara.speechtext import to_spoken, to_words
from recitara.validation.audibility import check_audibility
from recitara.validation.by_ear import check_words
from recitara.validation.model_files import RecogniserError
from recitara.validation.recogniser import (
    create_recogniser,
    fetch_listening_model,
    listening_model,
)
from recitara.validation.rewrites import doubtful_rewrites
from recitara.validation.timing import Listening, listen
from recitara.validation.transcript import check_transcript

__all__ = [
    "RecogniserError",
    "check_clip",
    "create_recogniser",
    "fetch_listening_model",
    "listening_model",
]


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
    line: str = "",
    sounds: Sequence[SaidAs] = (),
) -> ClipReport:
    """Test that a clip is audible and says ``expected``.

    ``expected`` may be the text of the page or its spoken form; both come to the same.
    ``quiet`` relaxes the level test for lines that are meant to be whispered. ``heading``
    means what it does for ``to_spoken``: a lone 'I' is then the number one. ``sounds`` are the
    words of ``line``, the text that the voice was given, whose sound it was told; they are
    compared by sound.
    """
    spoken = to_spoken(expected, language=language, heading=heading)
    audibility = check_audibility(clip, spoken, quiet=quiet)
    nothing_there = audibility.silent_share == 1
    words: tuple[WordCheck, ...] = ()
    if recogniser is None or not settings.enabled or nothing_there:
        transcript = TranscriptCheck(verdict=Verdict.SKIPPED, match=0.0)
    else:
        heard = listen(clip, recogniser.transcribe(clip, language=language))
        words, _ = check_words(line, sounds, heard.text)
        compare = partial(check_transcript, spoken, min_match=settings.min_match, language=language)
        transcript = _check_transcript(
            heard,
            len(to_words(spoken, language=language)),
            # What sounds as intended counts as written, however the recogniser spells it.
            lambda text, sure: compare(check_words(line, sounds, text)[1], confidence=sure),
        )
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
        words=words,
        rewrites=rewrites,
    )


def _check_transcript(
    heard: Listening, length: int, compare: Callable[[str, dict[str, float]], TranscriptCheck]
) -> TranscriptCheck:
    """Compare the transcript with the ``length`` words of the page."""
    check = compare(heard.text, heard.confidence)
    surplus = _words_after_the_end(check, length)
    if surplus and heard.is_impossibly_fast(surplus):
        heard = heard.without_last(surplus)
        check = compare(heard.text, heard.confidence)
    check = check.model_copy(update={"heard": heard.text})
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
