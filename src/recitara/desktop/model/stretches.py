"""How the stretches of a voice are drawn on a line."""

from collections.abc import Sequence

from recitara.contract.editing.phases import VoiceStretch

_NARROWEST = 0.06


def as_drawn(stretches: Sequence[VoiceStretch]) -> list[tuple[float, float]]:
    """Return the beginning and width of every stretch on the screen.

    A voice that changes after a few paragraphs has a stretch of hardly any length before that.
    It still has to be wide enough to be seen and clicked.
    """
    widths = [max(_NARROWEST, stretch.end - stretch.start) for stretch in stretches]
    total = sum(widths)
    shares = [width / total for width in widths]
    return [(sum(shares[:n]), share) for n, share in enumerate(shares)]
