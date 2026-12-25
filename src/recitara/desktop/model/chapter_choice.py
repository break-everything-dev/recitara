"""Choosing some chapters to read or to record, and what that will take."""

from collections.abc import Collection, Sequence

from recitara.contract.projects import ChapterInfo
from recitara.contract.wording.format import chapter_name, count, estimated_length, length
from recitara.desktop.model.making import Plan
from recitara.domain.engine import EngineInfo, EngineTier

_FILES = (
    "The finished files then have only what is chosen here; recordings of other chapters are kept."
)
HOW_TO_CHOOSE = "Tick some below, or write them like this: 1-3, 7."


def is_finished(chapter: ChapterInfo) -> bool:
    """Whether there is a recording that still fits."""
    return chapter.has_audio and not chapter.stale


def first_choice(chapters: Sequence[ChapterInfo], *, reading: bool) -> set[int]:
    """Return what to begin with: the next chapter that is not read, or not recorded."""
    open_ones = (c.index for c in chapters if not (c.has_script if reading else is_finished(c)))
    return {index for index in (next(open_ones, None),) if index is not None}


def numbered(chapter: ChapterInfo) -> str:
    """Return a name with the number that somebody would write: "3. Chapter III", "Chapter 3"."""
    number, name = chapter.index + 1, chapter_name(chapter.title, chapter.index)
    return name if name == f"Chapter {number}" else f"{number}. {name}"


def note_on(chapter: ChapterInfo, *, reading: bool) -> str:
    """Say how far a chapter is, and how long it is or will be."""
    if is_finished(chapter) and not reading:
        return f"{length(chapter.duration_s or 0)}, recorded"
    if chapter.stale and not reading:
        state = "to put together again" if chapter.remix_only else "changed since"
    elif not chapter.has_script:
        state = "not read yet"
    else:
        state = "has been read" if reading else "not recorded yet"
    return f"{_about(chapter.words)}, {state}"


def _about(words: int) -> str:
    return f"about {length(estimated_length(words))}"


def summary(chosen: Sequence[ChapterInfo], *, reading: bool, again: bool) -> str:
    """Say what the button will do with these chapters."""
    if not chosen:
        return HOW_TO_CHOOSE
    todo = [c for c in chosen if reading or again or not is_finished(c)]
    many = count(len(todo or chosen), "chapter")
    verb = "is" if len(todo or chosen) == 1 else "are"
    if not todo:
        return f"{many} {verb} recorded already. Only the files are written. {_FILES}"
    long = _about(sum(c.words for c in todo))
    if reading:
        return (
            f"{many} {verb} read, to find out who speaks and how. That makes {long} of audio later."
        )
    unread = any(not c.has_script for c in todo)
    how = "read and recorded" if unread else "recorded"
    return f"{many} {verb} {how}, {long} of audio. {_FILES}"


def button(chosen: Sequence[ChapterInfo], *, reading: bool, again: bool) -> str:
    """Return what the button says."""
    these = "this chapter" if len(chosen) == 1 else f"these {len(chosen)} chapters"
    if not chosen:
        these = "some chapters"
    if reading:
        return f"Read {these}"
    if chosen and not again and all(map(is_finished, chosen)):
        return "Write the files"
    return f"Record {these} again" if again else f"Make {these}"


def trial(plan: Plan) -> int | None:
    """Return the chapter to try first, while nothing has been recorded yet."""
    if plan.recorded or len(plan.included) < 2:
        return None
    return plan.included[0].index


def can_start_over(plan: Plan) -> bool:
    """Whether the whole book can be recorded again: it has been read, and there is something."""
    return plan.recorded > 0 and all(c.has_script for c in plan.included)


def before_starting_over(plan: Plan, engine: EngineInfo | None) -> str:
    """Say what recording the whole book again costs."""
    long = _about(sum(c.words for c in plan.included))
    money = ""
    if engine and engine.tier is EngineTier.REMOTE:
        money = f" The text is sent to {engine.name} again, and costs money again."
    return (
        f"{count(len(plan.included), 'chapter')}, {long} of audio, are spoken from the beginning, "
        "with the cast and the settings as they are now, even what is up to date. That takes as "
        f"long as the first time.{money} Each chapter you have stays until the new one is finished."
    )


def those(chapters: Sequence[ChapterInfo], indexes: Collection[int]) -> list[ChapterInfo]:
    """Return the chapters with these indexes, in the order of the book."""
    return [chapter for chapter in chapters if chapter.index in indexes]
