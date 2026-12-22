"""What the exporter is given."""

from pathlib import Path

from recitara.domain.base import Model


class FinishedChapter(Model):
    """A mastered chapter waiting to be encoded."""

    index: int
    title: str
    master: Path
    duration_s: float
