"""What can be heard on more than one page: a line of the script, and a sound."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from recitara.desktop.bridge.loudspeaker import Track
from recitara.desktop.model.script_notes import found_words
from recitara.domain.script import Segment

if TYPE_CHECKING:
    from recitara.client import Client


def line_track(book: str, chapter: int, segment: Segment) -> Track:
    """One line as it will sound in the book. A change to the line makes it another track."""
    return Track(
        id=f"line {segment.id} {segment.speaker} {segment.delivery.model_dump_json()}",
        make=lambda client: client.preview(book, chapter, segment.id),
    )


def sound_track(
    description: str, *, loop: bool, found: Callable[[str], None] | None = None
) -> Track:
    """A sample of a sound in plain words. ``found`` learns which recording they led to.

    It is told in a worker, so it has to be a signal or something else that may be called there.
    """

    def make(client: Client) -> bytes:
        sample = client.sound(description, loop=loop)
        if found:
            found(
                found_words(
                    title=sample.title,
                    author=sample.author,
                    licence=sample.licence,
                    page=sample.source_url,
                    server=sample.server,
                    synthetic=sample.synthetic,
                )
            )
        return sample.wav

    return Track(id=sound_id(description), make=make)


def sound_id(description: str) -> str:
    """Return the id of a sound's track."""
    return f"sound {description.strip()}"
