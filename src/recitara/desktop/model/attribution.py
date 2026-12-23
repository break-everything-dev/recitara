"""Which lines deserve a second look, and how to step through them."""

from collections.abc import Sequence

from recitara.domain.evidence import Basis
from recitara.domain.script import Segment

SURE_ENOUGH = 0.6
"""Below this the scan was closer to guessing than to knowing."""


def needs_check(segment: Segment) -> bool:
    """Whether somebody should look at who says this line."""
    return segment.speaker_basis is not Basis.USER and segment.speaker_confidence < SURE_ENOUGH


def goes_on(segment: Segment, spoken_before: Segment | None) -> bool:
    """Whether a line continues what the same person said earlier in the paragraph."""
    return (
        spoken_before is not None
        and spoken_before.paragraph == segment.paragraph
        and spoken_before.speaker == segment.speaker
    )


def lines_to_check(segments: Sequence[Segment]) -> list[Segment]:
    """Return the lines that need a look, in order."""
    return [segment for segment in segments if needs_check(segment)]


def neighbour_to_check(
    segments: Sequence[Segment], current: str | None, direction: int
) -> Segment | None:
    """Return the next (1) or previous (-1) line to check, going round at the end.

    The current line may itself be settled by now; its position still counts.
    """
    found = next((i for i, s in enumerate(segments) if s.id == current), -1)
    start = len(segments) if found < 0 and direction < 0 else found
    for step in range(1, len(segments) + 1):
        candidate = segments[(start + direction * step) % len(segments)]
        if candidate.id != current and needs_check(candidate):
            return candidate
    return None
