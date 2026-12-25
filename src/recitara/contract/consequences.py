"""What a change puts out of date, in words for the person who made it.

Nothing is decided here. The service works out from fingerprints which chapters still fit
(``project.stages``); this compares its answers from before and after the change.
"""

from collections.abc import Collection

from recitara.contract.projects import Stages, StageState


def to_do_again(before: Stages, after: Stages, settings: Collection[str] = ()) -> str:
    """Say what a change leads to, or nothing if it leads to nothing.

    ``settings`` are the names of those that were changed, if that is what it was about.
    """
    record = _to_record(after.rendered) - _to_record(before.rendered)
    mix = set(after.rendered.remix_only) - set(before.rendered.remix_only)
    sentences = []
    if after.cast.message and after.cast != before.cast:
        sentences.append(after.cast.message)
    if record and settings and all(name.startswith("validation.") for name in settings):
        # The takes are still there, and only what was heard in them has to be worked out again.
        sentences.append(f"{_chapters(record)} to be gone through again; the recordings are kept.")
    elif record:
        sentences.append(f"{_chapters(record)} to be recorded again.")
    if mix:
        sentences.append(
            f"{_chapters(mix)} to be put together again, which takes seconds; nothing is spoken "
            "anew."
        )
    if after.exported.stale and not before.exported.stale:
        sentences.append("The finished files have to be written again.")
    return " ".join(sentences)


def _to_record(stage: StageState) -> set[int]:
    return set(stage.pending) - set(stage.remix_only)


def _chapters(some: Collection[int]) -> str:
    return "1 chapter has" if len(some) == 1 else f"{len(some)} chapters have"
