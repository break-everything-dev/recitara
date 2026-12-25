"""The curated catalogue: real recordings that anyone may use for anything.

Only the list is part of Recitara. A recording is downloaded from its host the first time
a book needs it, checked against its checksum and kept. ``docs/sounds.md`` says how to add
one.
"""

import logging
from collections.abc import Sequence
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Literal

import httpx
from pydantic import Field, TypeAdapter

from recitara.contract.wording.format import count
from recitara.domain.base import Model
from recitara.domain.clip import Samples
from recitara.fetch import DownloadError, fetch
from recitara.internet import host_of
from recitara.ports import Progress
from recitara.soundscape.decode import decode_stereo
from recitara.soundscape.looping import seamless_loop
from recitara.soundscape.matching import Tags
from recitara.soundscape.prepare import LOW_CUT_HZ, finish_bed, finish_event
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import RemoteFile, Sound, SoundUnavailableError

_LOG = logging.getLogger(__name__)


class Recording(Model):
    """One entry of ``data/catalogue.json``."""

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    kind: Literal["bed", "event"]
    tags: tuple[str, ...] = Field(
        min_length=1, description="First what is heard, in full; then other ways to ask for it"
    )
    source: str = Field(description="The page that describes the file and states its licence")
    url: str = Field(description="The file itself")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(gt=0, description="How large the file is, to say so before it is fetched")
    licence: Literal["CC0-1.0", "Public domain"]
    author: str
    start_s: float = Field(default=0.0, ge=0)
    end_s: float | None = Field(default=None, gt=0)
    repeats_every_s: float | None = Field(
        default=None, gt=0, description="Events only: also usable as a bed in which it recurs"
    )
    on_the_beat: bool = Field(
        default=False, description="Beds only: trimmed to whole beats, to be looped as it is"
    )
    strokes: int | None = Field(
        default=None, ge=1, le=12, description="Clocks and bells: how often it strikes"
    )
    stroke_every_s: float | None = Field(
        default=None, gt=0, description="A single stroke that may be repeated this far apart"
    )
    low_cut_hz: float = Field(
        default=LOW_CUT_HZ,
        ge=LOW_CUT_HZ,
        le=1000,
        description="Removes what is below; raise it where traffic rumbles under a bird",
    )
    high_cut_hz: float | None = Field(
        default=None, ge=500, description="Dulls what is above: heard from afar or through a wall"
    )
    notes: str = Field(default="", description="What was heard or measured; why it was trimmed")


@cache
def load_catalogue() -> tuple[Recording, ...]:
    """Read the list that ships with Recitara."""
    text = resources.files("recitara.soundscape").joinpath("data/catalogue.json").read_bytes()
    return TypeAdapter(tuple[Recording, ...]).validate_json(text)


class RecordingShop:
    """Turns catalogue entries into prepared sounds, fetching each recording once."""

    def __init__(self, folder: Path, shelf: Shelf, *, allow_download: bool) -> None:
        self._folder = folder
        self._shelf = shelf
        self._allow_download = allow_download

    def sounds(self, recordings: tuple[Recording, ...]) -> list[Sound]:
        """Offer every recording."""
        return [self._offer(recording) for recording in recordings]

    def _offer(self, recording: Recording) -> Sound:
        return Sound(
            id=recording.id,
            title=recording.title,
            tags=Tags.of(recording.tags),
            loops=recording.kind == "bed",
            # A recording sounds the same whatever the seed.
            load=lambda _seed: self._load(recording),
            licence=recording.licence,
            author=recording.author,
            source_url=recording.source,
            preference=0.1,
            repeats_every_s=recording.repeats_every_s,
            strokes=recording.strokes,
            stroke_every_s=recording.stroke_every_s,
            file=RemoteFile(
                host_of(recording.url), recording.bytes / 1e6, lambda: self._is_here(recording)
            ),
        )

    def _is_here(self, recording: Recording) -> bool:
        prepared = self._shelf.has(recording.id, _ingredients(recording))
        return prepared or self._target(recording).exists()

    def fetch(self, recordings: Sequence[Recording], progress: Progress) -> None:
        """Fetch what is not here yet, so that no recording has to wait for it.

        A file that is not to be had stops nobody from getting the others, and a server that is
        out is not asked for more. What is missing in the end is said.
        """
        missing = [recording for recording in recordings if not self._is_here(recording)]
        total = sum(recording.bytes for recording in missing)
        done = 0
        out: set[str] = set()
        reasons: list[str] = []
        for recording in missing:
            host = host_of(recording.url)
            if host not in out:
                try:
                    self._fetched(recording, _OneOfMany(progress, done, total))
                except DownloadError as error:
                    reasons.append(f"{str(error).rstrip('.')}.")
                    if error.server_is_out:
                        out.add(host)
            done += recording.bytes
        lacking = sum(not self._is_here(recording) for recording in missing)
        if lacking:
            raise DownloadError(
                f"{lacking} of {count(len(recordings), 'sound')} are still missing. "
                f"{' '.join(reasons[:3])}"
            )

    def _load(self, recording: Recording) -> Samples:
        return self._shelf.get(
            recording.id, _ingredients(recording), lambda: self._prepare(recording)
        )

    def _prepare(self, recording: Recording) -> Samples:
        original = self._original(recording)
        is_bed = recording.kind == "bed"
        part = decode_stereo(
            original,
            start_s=recording.start_s,
            end_s=recording.end_s,
            width=0.6 if is_bed else 0.3,
        )
        if is_bed:
            loop = seamless_loop(part, on_the_beat=recording.on_the_beat)
            return finish_bed(
                loop, low_cut_hz=recording.low_cut_hz, high_cut_hz=recording.high_cut_hz
            )
        return finish_event(
            part, low_cut_hz=recording.low_cut_hz, high_cut_hz=recording.high_cut_hz
        )

    def _target(self, recording: Recording) -> Path:
        suffix = Path(httpx.URL(recording.url).path).suffix
        return self._folder / f"{recording.id}-{recording.sha256[:8]}{suffix}"

    def _fetched(self, recording: Recording, progress: Progress | None = None) -> Path:
        what = f"the sound “{recording.title}”"
        target = self._target(recording)
        return fetch(recording.url, target, sha256=recording.sha256, progress=progress, what=what)

    def _original(self, recording: Recording) -> Path:
        if not self._allow_download and not self._target(recording).exists():
            raise SoundUnavailableError(f"“{recording.title}” is not downloaded yet.")
        try:
            return self._fetched(recording)
        except DownloadError as error:
            if error.server_is_out:
                # Do not make the user wait for the same timeout every time.
                self._allow_download = False
                _LOG.info("Sound downloads are off for now: %s", error)
            raise SoundUnavailableError(str(error)) from error


class _OneOfMany:
    """Progress of one file, told as a part of all of them."""

    def __init__(self, whole: Progress, before: int, total: int) -> None:
        self._whole = whole
        self._before = before
        self._total = total

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        """Pass it on."""
        self._whole.update(stage, min(self._before + done, self._total), self._total, message)


def _ingredients(recording: Recording) -> tuple[object, ...]:
    """Return what decides how the prepared sound turns out."""
    return (
        recording.sha256,
        recording.start_s,
        recording.end_s,
        recording.kind,
        recording.on_the_beat,
        recording.low_cut_hz,
        recording.high_cut_hz,
    )
