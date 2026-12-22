"""What a long-running use case has to say when it is done."""

from recitara.domain.base import Model


class Outcome(Model):
    """A sentence for the user, and anything they should know although nothing failed."""

    summary: str
    warnings: tuple[str, ...] = ()


def chapters_text(count: int) -> str:
    """Return '1 chapter' or '7 chapters'."""
    return "1 chapter" if count == 1 else f"{count} chapters"


def duration_text(seconds: float) -> str:
    """Return a duration as people say it: '48 s', '12 min', '3 h 05 min'."""
    if seconds < 60:
        return f"{seconds:.0f} s"
    minutes = round(seconds / 60)
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02} min"
