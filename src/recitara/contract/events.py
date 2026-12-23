"""What the service tells a client without being asked."""

from pydantic import AwareDatetime, Field

from recitara.contract.jobs import Job
from recitara.domain.base import Model


class News(Model):
    """What changed since the last news."""

    complete: bool = False
    """The first news of a connection says how everything is. What it does not name is gone."""
    jobs: tuple[Job, ...] = ()
    """The jobs that changed, newest first."""
    projects: dict[str, AwareDatetime | None] = Field(default_factory=dict)
    """The projects that changed, and when; ``None`` if one is gone."""


class Farewell(Model):
    """The service ends on purpose. Starting it again is up to a person."""

    reason: str
