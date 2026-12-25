"""What the check of a recording found, in human words."""

from recitara.contract.wording.format import join
from recitara.desktop.model.typeset import typeset
from recitara.domain.report import ChapterReport, ClipReport, Verdict, WordIssueKind


def verdict_of(clip: ClipReport) -> Verdict:
    """Return the worst of what we know. Words that were replaced deserve an ear, too."""
    if clip.rewrites and clip.verdict in {Verdict.SKIPPED, Verdict.PASS}:
        return Verdict.WARN
    return clip.verdict


def lines_to_hear(report: ChapterReport) -> list[ClipReport]:
    """Return the lines the check had doubts about, but not those somebody found fine."""
    doubtful = {Verdict.WARN, Verdict.FAIL}
    return [c for c in report.clips if not c.accepted and verdict_of(c) in doubtful]


def was_checked(report: ChapterReport) -> bool:
    """Whether anything was compared at all."""
    return any(verdict_of(clip) is not Verdict.SKIPPED for clip in report.clips)


def _quoted(words: list[str]) -> str:
    return join([f"“{typeset(word)}”" for word in words])


def describe_problem(clip: ClipReport) -> str:
    """Return one or two sentences that tell a listener what to listen for."""
    issues = clip.transcript.issues
    missing = [i.expected for i in issues if i.kind is WordIssueKind.MISSING]
    extra = [i.heard for i in issues if i.kind is WordIssueKind.EXTRA]
    sentences = [f"{problem.removesuffix('.')}." for problem in clip.audibility.problems]
    if missing:
        sentences.append(f"We could not hear {_quoted(missing)}.")
    if extra:
        sentences.append(f"We heard {_quoted(extra)}, which is not in the book.")
    sentences += [
        f"{_quoted([w.word])} should sound like “{w.respelling}”"
        + (f" and was heard as {_quoted([w.heard])}." if w.heard else " and was not heard.")
        for w in clip.words
        if w.verdict in {Verdict.WARN, Verdict.FAIL}
    ]
    odd = {word.word.lower() for word in clip.words}
    sentences += [
        f"The voice was asked to say {_quoted([r.spoken])} for {_quoted([r.written])}."
        for r in clip.rewrites
    ]
    sentences += [
        f"{_quoted([i.expected])} sounded like {_quoted([i.heard])}."
        for i in issues
        if i.kind is WordIssueKind.DIFFERENT and i.expected not in odd
    ]
    return " ".join(sentences) or "The recording and the page do not quite agree."
