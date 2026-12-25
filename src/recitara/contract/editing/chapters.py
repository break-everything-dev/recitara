"""Chapters as people write them down: "1-3, 7"."""

from collections.abc import Iterable

from recitara.contract.errors import InvalidChangeError


def chapters_meant(text: str) -> tuple[int, ...]:
    """Turn "1-3, 7" into indexes counted from 0.

    Raises ``InvalidChangeError`` with a sentence that shows how to write it.
    """
    chosen: set[int] = set()
    for part in text.split(","):
        first, dash, last = part.strip().partition("-")
        try:
            start, end = int(first), int(last if dash else first)
        except ValueError:
            start, end = 0, 0
        if not 1 <= start <= end:
            raise InvalidChangeError(f"“{text}” is not a list of chapters. Write 3 or 1-3,7.")
        chosen.update(range(start - 1, end))
    return tuple(sorted(chosen))


def in_ranges(indexes: Iterable[int]) -> str:
    """Write indexes counted from 0 the way ``chapters_meant`` reads them: "1-3, 7"."""
    runs: list[list[int]] = []
    for index in sorted(set(indexes)):
        if runs and index == runs[-1][-1] + 1:
            runs[-1].append(index)
        else:
            runs.append([index])
    return ", ".join(
        str(run[0] + 1) if len(run) == 1 else f"{run[0] + 1}-{run[-1] + 1}" for run in runs
    )
