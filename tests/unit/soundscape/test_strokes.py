"""Listeners count along when a clock strikes."""

from pathlib import Path

import numpy as np
import pytest

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples
from recitara.soundscape.catalogue import RecordingShop, load_catalogue
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.strokes import strokes_in
from recitara.soundscape.synth import synthetic_sounds


@pytest.mark.parametrize(
    ("description", "strokes"),
    [
        ("old clock striking midnight", 12),
        ("deep tower bell tolling noon", 12),
        ("the clock struck three", 3),
        ("clock striking 7", 7),
        ("a single clock striking eleven", 11),
        ("twelve strokes of the church clock", 12),
        ("the bell tolled once", 1),
        ("a single deep stroke of a bell at midnight", 1),
        ("the clock chimed the half hour", 1),
        ("clock chiming a quarter past nine", 1),
        ("clock striking", None),
        ("one of the bells ringing", None),
        ("clock striking thirteen", None),
        ("graveyard at midnight", None),
        ("three owls hooting", None),
    ],
)
def test_the_hour_is_understood(description: str, strokes: int | None) -> None:
    assert strokes_in(description) == strokes


@pytest.fixture(scope="module")
def offline(tmp_path_factory: pytest.TempPathFactory) -> MatchingLibrary:
    shelf = Shelf(tmp_path_factory.mktemp("sounds"))
    return MatchingLibrary(synthetic_sounds(shelf), shelf)


@pytest.mark.parametrize(
    ("description", "strokes"),
    [
        ("mantel clock striking one", 1),
        ("clock striking", 3),
        ("clock striking seven", 7),
        ("old clock striking midnight", 12),
        ("church bell tolling twelve", 12),
    ],
)
def test_as_many_strokes_are_heard(
    offline: MatchingLibrary, description: str, strokes: int
) -> None:
    asset = offline.find(description, loop=False)
    assert asset is not None
    assert blows(asset.clip.samples) == strokes


def test_only_a_counted_sound_has_to_be_heard_to_its_end(offline: MatchingLibrary) -> None:
    whole = {
        description: asset.whole
        for description in ("clock striking four", "clock striking", "knock on the door")
        if (asset := offline.find(description, loop=False))
    }
    assert whole == {
        "clock striking four": True,
        "clock striking": False,
        "knock on the door": False,
    }


def test_a_recording_of_six_strokes_is_only_used_for_six(tmp_path: Path) -> None:
    shelf = Shelf(tmp_path)
    shop = RecordingShop(tmp_path, shelf, allow_download=False)
    library = MatchingLibrary(shop.sounds(load_catalogue()), shelf)
    chosen = {
        hour: {library.choose(f"clock striking {hour}", loop=False, seed=s)[0].id for s in range(9)}
        for hour in ("five", "six")
    }
    assert "clock-striking-six" not in chosen["five"]
    assert "clock-striking-six" in chosen["six"]


def blows(samples: Samples) -> int:
    """Count the moments at which the treble jumps up."""
    treble = np.diff(samples.mean(axis=1), n=2)
    frame = RATE // 50
    level = np.square(treble[: len(treble) // frame * frame]).reshape(-1, frame).mean(axis=1)
    before = np.concatenate(([level.max() * 1e-6] * 5, level))
    jumps = [
        index
        for index, now in enumerate(level)
        if now > 0.05 * level.max() and now > 4 * before[index : index + 5].max()
    ]
    return len(jumps)
