"""One sound the library can offer, wherever it comes from."""

from collections.abc import Callable
from dataclasses import dataclass

from recitara.domain.clip import Samples
from recitara.ports import RecitaraError
from recitara.soundscape.matching import Tags


class SoundUnavailableError(RecitaraError):
    """The sound exists but cannot be had right now, for example without internet."""


@dataclass(frozen=True, slots=True)
class RemoteFile:
    """A file on somebody's server that we keep once we have it."""

    host: str
    size_mb: float
    is_here: Callable[[], bool]


@dataclass(frozen=True, slots=True)
class Sound:
    """A sound on offer. Nothing is downloaded, decoded or generated until ``load``."""

    id: str
    title: str
    tags: Tags
    loops: bool
    """True for a bed that can run for minutes, False for a one-off event."""
    load: Callable[[int], Samples]
    """Return the prepared sound for a seed. May raise ``SoundUnavailableError``."""
    licence: str
    author: str = ""
    source_url: str = ""
    synthetic: bool = False
    preference: float = 0.0
    """Added to the match score, so that better sources win when the match is similar."""
    repeats_every_s: float | None = None
    """An event with this set also makes a bed, in which it recurs at about this interval."""
    strokes: int | None = None
    """How often a clock or bell strikes in it, where that is fixed."""
    stroke_every_s: float | None = None
    """A single stroke with this set strikes as often as asked, at this interval."""
    has_moments: bool = True
    """A bed with this set also makes an event: a stretch that rises and falls away."""
    file: "RemoteFile | None" = None
    """What has to be fetched before it can be heard for the first time, if anything has."""

    @property
    def strikes(self) -> bool:
        """Whether this is a clock or bell whose strokes a listener might count."""
        return self.strokes is not None or self.stroke_every_s is not None
