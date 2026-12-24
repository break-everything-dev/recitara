"""Decides whether a transcript shows a fault in the recording or a slip of the recogniser.

A recogniser gets a word wrong now and then, mostly names, and never the same way twice. A
speech engine that fails drops a phrase, repeats one, stops early or babbles on. So single
odd words are forgiven, and runs of them are not.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby

from recitara.domain.report import TranscriptCheck, Verdict, WordIssue, WordIssueKind
from recitara.speechtext import to_words
from recitara.validation.alignment import ALIKE, Fit, Step, align
from recitara.validation.phonetics import similarity, tells_another_story

_SHORT = 3
"""Up to this many words a recogniser has too little to go on to be trusted alone."""

_ANOTHER_WORD = 0.35
"""Less alike than this is not a mishearing. The worst honest slips we measured, such as
'thadine' for 'Gardenias', still scored above 0.4; words swapped on purpose below 0.3."""

_BELIEVES_ITSELF = 0.5
"""Words swapped on purpose were heard with a confidence of 0.8 and more."""

_UNSTRESSED_WORDS = (
    "a an the and or but of to in on at by for from with as if is are was were be been am it its "
    "he she his her him they them their we us our you your i me my that this than then there had "
    "has have do did will would could should shall can may so oh ah sir who what which "
    "when very upon into o e"
)
_UNSTRESSED = frozenset(_UNSTRESSED_WORDS.split())
"""Words that readers swallow and recognisers lose. One of them missing proves nothing. 'No' and
'not' are not among them, because without them a sentence says the opposite."""

_KINDS = {
    Fit.MISSING: WordIssueKind.MISSING,
    Fit.EXTRA: WordIssueKind.EXTRA,
    Fit.DIFFERENT: WordIssueKind.DIFFERENT,
}


@dataclass(frozen=True, slots=True)
class _Stretch:
    """Consecutive steps that do not fit, between two that do."""

    steps: tuple[Step, ...]
    is_last: bool

    def words(self, fit: Fit) -> list[str]:
        """Return the words concerned: heard ones if extra, expected ones otherwise."""
        return [
            word
            for step in self.steps
            if step.fit is fit
            for word in (step.heard if fit is Fit.EXTRA else step.expected)
        ]


def check_transcript(
    expected: str,
    heard: str,
    *,
    min_match: float,
    language: str = "en",
    confidence: Mapping[str, float] | None = None,
) -> TranscriptCheck:
    """Compare the text of a line with what a recogniser heard.

    ``confidence`` tells for comparable words how sure the recogniser was, from 0 to 1.
    """
    page = to_words(expected, language=language)
    said = to_words(heard, language=language)
    if not page:
        return TranscriptCheck(verdict=Verdict.PASS, match=1.0, heard=heard)
    steps = align(page, said)
    accounted = sum(len(s.expected) for s in steps if s.fit in (Fit.SAME, Fit.ALIKE))
    match = accounted / len(page)
    if len(page) <= _SHORT:
        verdict = _judge_short(page, said, steps, match)
    else:
        verdict = _judge(steps, page, match, min_match)
    if verdict is Verdict.WARN and accounted and _is_guess(steps, confidence or {}):
        verdict = Verdict.PASS
    return TranscriptCheck(
        verdict=verdict,
        match=round(match, 3),
        heard=heard,
        issues=tuple(_issues(steps)),
    )


def _is_guess(steps: Sequence[Step], confidence: Mapping[str, float]) -> bool:
    """Whether the recogniser did not believe itself what it wrote for the odd words.

    A doubt it has about its own ears is no evidence against the voice. Faults are not
    excused this way, only what would have been a remark; and not a line of which it
    understood nothing at all, because then the voice may be to blame.
    """
    odd = [
        confidence.get(word, 1.0)
        for step in steps
        if step.fit in (Fit.DIFFERENT, Fit.EXTRA)
        for word in step.heard
    ]
    return bool(odd) and sum(odd) / len(odd) < _BELIEVES_ITSELF


def _judge(steps: Sequence[Step], page: Sequence[str], match: float, min_match: float) -> Verdict:
    stretches = list(_stretches(steps))
    odd = [step for stretch in stretches for step in stretch.steps]
    unaccounted = sum(len(step.expected) for step in odd)
    if any(_is_fault(stretch, page) for stretch in stretches):
        return Verdict.FAIL
    if match < min_match:
        return Verdict.FAIL if unaccounted >= 3 else Verdict.WARN
    misheard = [s for s in odd if s.fit is Fit.DIFFERENT and s.expected[0] not in _UNSTRESSED]
    return Verdict.WARN if misheard else Verdict.PASS


def _judge_short(
    page: Sequence[str], said: Sequence[str], steps: Sequence[Step], match: float
) -> Verdict:
    """Judge an exclamation. Only gross faults count: 'Oh!' is often heard as 'Ugh'."""
    # Not counting "quiz or drum" as three words, once it was taken for a quizzerdrome.
    odd = [step for step in steps if step.fit not in (Fit.SAME, Fit.ALIKE)]
    too_much = sum(len(step.heard) - len(step.expected) for step in odd)
    extra = [word for step in steps if step.fit is Fit.EXTRA for word in step.heard]
    repeats = sum(any(similarity(word, other) >= ALIKE for other in page) for word in extra)
    stutters = _longest_run(said) >= 3 > _longest_run(page)
    misleads = any(
        tells_another_story(written, spoken)
        for step in steps
        if step.fit is Fit.DIFFERENT
        for written, spoken in zip(step.expected, step.heard, strict=False)
    )
    if too_much >= 3 or stutters or misleads or repeats >= max(2, len(page)):
        return Verdict.FAIL
    return Verdict.PASS if match == 1 and too_much <= 1 else Verdict.WARN


def _longest_run(words: Sequence[str]) -> int:
    """Return how often one word is said in a row: 3 for 'God, God, God'."""
    return max((len(list(group)) for _, group in groupby(words)), default=0)


def _is_fault(stretch: _Stretch, page: Sequence[str]) -> bool:
    missing, extra = stretch.words(Fit.MISSING), stretch.words(Fit.EXTRA)
    different = stretch.words(Fit.DIFFERENT)
    if len(missing) >= 2 or len(extra) >= 3 or len(different) >= 3:
        return True
    if any(word not in _UNSTRESSED for word in missing) or any(map(_is_another, stretch.steps)):
        return True
    if stretch.is_last and (missing or len(extra) >= 2):
        return True
    return len(extra) == 2 and _is_repetition(extra, page, stretch.steps[0].at)


def _is_another(step: Step) -> bool:
    """Whether a different word was said, rather than the right one misheard."""
    if step.fit is not Fit.DIFFERENT or step.expected[0] in _UNSTRESSED:
        return False
    written, said = step.expected[0], step.heard[0]
    for ending in ("ing", "ed", "ly"):  # What 'wringing' and 'clapping' share proves nothing.
        if written.endswith(ending) and said.endswith(ending):
            written, said = written.removesuffix(ending), said.removesuffix(ending)
    return similarity(written, said) < _ANOTHER_WORD


def _is_repetition(extra: Sequence[str], page: Sequence[str], at: int) -> bool:
    """Whether the extra words were said just before or are about to be said."""
    phrase = "".join(extra)
    before, after = page[max(0, at - len(extra)) : at], page[at : at + len(extra)]
    return any(similarity(phrase, "".join(words)) > 0.8 for words in (before, after))


def _stretches(steps: Sequence[Step]) -> Iterator[_Stretch]:
    fits = [(step.fit in (Fit.SAME, Fit.ALIKE), step) for step in steps]
    groups = [(key, [step for _, step in group]) for key, group in groupby(fits, lambda f: f[0])]
    for index, (fitting, group) in enumerate(groups):
        if not fitting:
            yield _Stretch(tuple(group), is_last=index == len(groups) - 1)


def _issues(steps: Sequence[Step]) -> Iterator[WordIssue]:
    for step in steps:
        if step.fit in _KINDS:
            yield WordIssue(
                kind=_KINDS[step.fit],
                expected=" ".join(step.expected),
                heard=" ".join(step.heard),
                word_index=step.at,
            )
