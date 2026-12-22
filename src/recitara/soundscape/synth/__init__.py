"""Sounds made from scratch: always there, offline, and nobody's property."""

import numpy as np

from recitara.domain.clip import Samples
from recitara.soundscape.matching import Tags
from recitara.soundscape.prepare import finish_bed, finish_event
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import Sound
from recitara.soundscape.synth.recipes import BEDS, EVENTS, Recipe

_VARIATIONS = 4
"""Different renderings per sound. Enough for variety without filling the disk."""


def synthetic_sounds(shelf: Shelf) -> list[Sound]:
    """Offer everything that can be generated."""
    return [_offer(recipe, shelf) for recipe in (*BEDS, *EVENTS)]


def _offer(recipe: Recipe, shelf: Shelf) -> Sound:
    def load(seed: int) -> Samples:
        variation = seed % _VARIATIONS
        return shelf.get(recipe.id, ("synthetic", variation), lambda: render(recipe, variation))

    return Sound(
        id=f"synthetic:{recipe.id}",
        title=recipe.title,
        tags=Tags.of(recipe.tags),
        loops=recipe.loops,
        load=load,
        licence="CC0-1.0",
        author="Recitara (generated)",
        synthetic=True,
        repeats_every_s=recipe.repeats_every_s,
        stroke_every_s=recipe.stroke_every_s,
        has_moments=recipe.has_moments,
    )


def render(recipe: Recipe, variation: int) -> Samples:
    """Generate and prepare one variation of a sound."""
    raw = recipe.make(np.random.default_rng(variation))
    if recipe.loops:
        return finish_bed(raw)
    return finish_event(raw, fade_out_s=0.4)
