"""Is everything in place? What the service finds when it looks at itself and its surroundings."""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model


class Condition(StrEnum):
    """How a part is doing."""

    OK = "ok"
    ADVICE = "advice"
    """Works, but not as well as it could."""
    PROBLEM = "problem"
    """Making an audiobook will fail."""


class Part(StrEnum):
    """What is looked at, in this order."""

    FFMPEG = "ffmpeg"
    ENGINES = "engines"
    LISTENING = "listening"
    READER = "reader"
    INTERNET = "internet"
    DISK = "disk"
    BOOKS = "books"


class Finding(Model):
    """What came of looking at one part."""

    part: Part
    condition: Condition
    detail: str = Field(description="How it is")
    remedy: str = Field(
        default="", description="What to do about it in a terminal; a window has its own ways"
    )
    not_asked: str = Field(
        default="",
        description="Whom it would take to know more: a service on the internet that is only asked "
        "if somebody wants it",
    )
