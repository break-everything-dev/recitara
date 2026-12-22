"""Lays a background sound under each scene."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from recitara.audio.levels import Floats, to_db
from recitara.domain.script import Ambience, Scene
from recitara.domain.settings import ProductionSettings
from recitara.ports import SoundAsset, SoundLibrary
from recitara.render.timeline import Timeline

SCENE_FADE_S = 3.0


@dataclass(slots=True)
class Bed:
    """A background sound that runs through one or more scenes."""

    asset: SoundAsset
    start_s: float
    end_s: float
    level_db: Floats
    """At rest, relative to an ordinary line, at the moments of ``curves.times``."""
    serves: set[tuple[str, str]] = field(default_factory=set)
    """Scene id and description of every ambience it is played for."""
    _swells: list[tuple[float, Floats]] = field(default_factory=list)

    def swell(self, peak_db: float, shape: Floats) -> None:
        """Rise to ``peak_db`` where ``shape`` is 1, stay at rest where it is 0."""
        self._swells.append((peak_db, shape))

    @property
    def amplitude(self) -> Floats:
        """How loud it is, swells included."""
        level = self.level_db
        for peak_db, shape in self._swells:
            level = np.maximum(level, self.level_db + (peak_db - self.level_db) * shape)
        return np.asarray(10 ** (level / 20))

    def runs_at(self, time_s: float) -> bool:
        """Whether it can be heard at that moment."""
        return self.start_s <= time_s <= self.end_s


def lay_beds(
    scenes: Sequence[Scene],
    timeline: Timeline,
    sounds: SoundLibrary,
    settings: ProductionSettings,
    at: Floats,
) -> list[Bed]:
    """Return the beds of a chapter.

    A sound that carries on from one scene to the next is one bed: the rain does not start
    again because somebody entered the house.
    """
    beds: list[Bed] = []
    for scene in scenes:
        span = _span(scene, timeline)
        if span is None:
            continue
        start, end = span
        found = [
            (one, sounds.find(one.sound, loop=True, seed=settings.seed)) for one in scene.ambience
        ]
        present = [(one, asset) for one, asset in found if asset is not None]
        for ambience, asset in present:
            level = _level_db(ambience, settings, sharing=len(present))
            running = next((b for b in beds if b.asset.id == asset.id and b.end_s >= start), None)
            if running is None:
                running = Bed(asset, start, end, np.full(len(at), level))
                beds.append(running)
            else:
                glide = np.clip((at - start) / SCENE_FADE_S + 0.5, 0, 1)
                running.level_db = running.level_db + (level - running.level_db) * glide
                running.end_s = max(running.end_s, end)
            running.serves.add((scene.id, ambience.sound))
    return beds


def _level_db(ambience: Ambience, settings: ProductionSettings, *, sharing: int) -> float:
    level = settings.soundscape.bed_level if ambience.level is None else ambience.level
    # Several sounds share the level, so that a busy scene is as quiet as any other.
    return to_db(level) - 10 * math.log10(sharing)


def _span(scene: Scene, timeline: Timeline) -> tuple[float, float] | None:
    """Return when a scene starts, and when whatever follows it does."""
    placed = timeline.placed
    inside = [
        index
        for index, one in enumerate(placed)
        if scene.first_paragraph <= one.take.utterance.paragraph <= scene.last_paragraph
    ]
    if not inside:
        return None
    first, following = inside[0], inside[-1] + 1
    start = placed[first].start_s if first > 0 else 0.0
    end = placed[following].start_s if following < len(placed) else timeline.duration_s
    return start, end
