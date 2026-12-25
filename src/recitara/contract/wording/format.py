"""Numbers, times and dates in plain words."""

import math
import re
from collections.abc import Sequence
from datetime import datetime

WORDS_PER_MINUTE = 155
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
"""Our own, because those of the system follow its language, and everything else is English."""
_ONLY_A_NUMBER = re.compile(r"(?:[ivxlcdm]+|\d+)\.?", re.IGNORECASE)


def _rounded(value: float) -> int:
    """Round halves up, as people do, and not to the nearest even number."""
    return math.floor(value + 0.5)


def number(value: int) -> str:
    """Return "1,200"."""
    return f"{value:,}"


def count(value: int, one: str, many: str = "") -> str:
    """Return "1 line" for ``count(1, "line")`` and "3 voices" for ``count(3, "voice")``."""
    return f"{number(value)} {one if value == 1 else many or one + 's'}"


def length(seconds: float) -> str:
    """Return the length of a recording: "48 sec", "12 min", "3 h 05 min"."""
    total = _rounded(seconds)
    if total < 60:
        return f"{total} sec"
    minutes = _rounded(total / 60)
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02} min"


def clock(seconds: float) -> str:
    """Return a position in a recording: "0:07", "12:40", "1:02:03"."""
    total = max(0, math.floor(seconds))
    hours, minutes, rest = total // 3600, total % 3600 // 60, total % 60
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def moment(when: datetime) -> str:
    """Return a time as the clock on this computer shows it: "24 Dec 2026, 18:45"."""
    here = when.astimezone()
    return f"{here.day} {_MONTHS[here.month - 1]} {here.year}, {here:%H:%M}"


def size(amount: int) -> str:
    """Return the size of a file."""
    if amount < 1_000_000:
        return f"{max(1, _rounded(amount / 1000))} kB"
    if amount < 1_000_000_000:
        return f"{_rounded(amount / 1_000_000)} MB"
    return f"{amount / 1_000_000_000:.1f} GB"


def percent(share: float) -> str:
    """Return "42 %"."""
    return f"{_rounded(share * 100)} %"


def estimated_length(words: int) -> float:
    """Return roughly how many seconds a text takes to read aloud."""
    return words / WORDS_PER_MINUTE * 60


def join(words: Sequence[str]) -> str:
    """Join words as a sentence would: "warm, dark and soft"."""
    if len(words) < 2:
        return words[0] if words else ""
    return f"{', '.join(words[:-1])} and {words[-1]}"


def capitalise(text: str) -> str:
    """Make the first letter a capital, and leave the others alone."""
    return text[:1].upper() + text[1:]


def chapter_name(title: str, index: int) -> str:
    """Return a title that makes sense in a sentence: "IV" alone becomes "Chapter IV"."""
    trimmed = title.strip()
    if not trimmed:
        return f"Chapter {index + 1}"
    if _ONLY_A_NUMBER.fullmatch(trimmed):
        return f"Chapter {trimmed.removesuffix('.')}"
    return trimmed
