"""What can be generated, and what it answers to."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from recitara.domain.clip import Samples
from recitara.soundscape.synth import (
    fire_and_night,
    friction,
    horns,
    metal,
    moods,
    objects,
    places,
    water,
    weather,
)
from recitara.soundscape.synth.toolkit import Rng


@dataclass(frozen=True, slots=True)
class Recipe:
    """A generator and what it sounds like."""

    id: str
    title: str
    make: Callable[[Rng], Samples]
    tags: tuple[str, ...]
    """First what is heard, in full; then other ways to ask for it."""
    loops: bool = True
    repeats_every_s: float | None = None
    stroke_every_s: float | None = None
    has_moments: bool = True


BEDS = (
    Recipe(
        "wind",
        "Wind",
        weather.wind,
        ("wind", "blowing wind", "high wind", "moor", "mountains", "roaring wind", "winter"),
    ),
    Recipe(
        "howling-wind",
        "Howling wind",
        weather.howling_wind,
        ("howling wind", "wind", "eerie wind", "whistling wind", "strong wind", "storm"),
    ),
    Recipe(
        "draught",
        "Draught in old walls",
        places.draught,
        (
            "soft wind in a stone hall",
            "soft wind",
            "soft wind in a house",
            "soft wind from inside",
            "wind in a cave",
            "wind in a church",
            "distant wind",
        ),
    ),
    Recipe(
        "rustling-leaves",
        "Rustling leaves",
        weather.rustling_leaves,
        ("rustling leaves", "leaves", "forest", "forest wind", "breeze in leaves", "garden"),
    ),
    Recipe(
        "light-rain",
        "Light rain",
        partial(weather.rain, heaviness=0.2),
        ("light rain", "rain", "dripping rain", "pattering rain", "falling rain"),
    ),
    Recipe(
        "heavy-rain",
        "Heavy rain",
        partial(weather.rain, heaviness=0.9),
        ("heavy rain", "rain", "storm of rain", "pattering rain", "falling rain", "pouring rain"),
    ),
    Recipe(
        "rain-on-window",
        "Rain on a window",
        weather.rain_on_window,
        (
            "rain on a window",
            "rain pattering on a window",
            "rain ticking on a window",
            "rain on glass",
            "rain from inside",
        ),
    ),
    Recipe(
        "sea-waves",
        "Waves on a shore",
        water.sea_waves,
        ("sea", "beach", "waves on a beach", "breaking waves", "roaring sea", "lapping waves"),
    ),
    Recipe(
        "stream",
        "Stream",
        water.stream,
        ("stream", "babbling stream", "trickling water", "stream in a forest"),
    ),
    Recipe(
        "cave-drips",
        "Dripping cave",
        water.cave_drips,
        ("water dripping in a cave", "cave", "dripping", "dripping water", "wet cave"),
    ),
    Recipe(
        "crackling-fire",
        "Crackling fire",
        fire_and_night.crackling_fire,
        ("crackling fire", "fire", "roaring fire", "wood fire", "burning fire"),
    ),
    Recipe(
        "night-crickets",
        "Crickets at night",
        fire_and_night.night_crickets,
        (
            "crickets at night",
            "crickets",
            "night",
            "summer night",
            "singing crickets",
            "meadow at night",
        ),
    ),
    Recipe(
        "room-tone",
        "Quiet room",
        partial(places.room_tone, size=0.2),
        ("room", "house", "quiet room", "house at night"),
        has_moments=False,
    ),
    Recipe(
        "hall-tone",
        "Large hall",
        partial(places.room_tone, size=0.9),
        ("hall", "church", "stone church", "quiet church", "large room", "theatre"),
        has_moments=False,
    ),
    Recipe(
        "crowd-murmur",
        "Murmuring company",
        places.crowd_murmur,
        ("murmuring crowd", "crowd", "tavern", "party", "market"),
    ),
    Recipe(
        "ship-creaking",
        "Ship's timbers",
        places.ship_creaking,
        (
            "creaking ship",
            "ship",
            "creaking ship timbers",
            "groaning ship timbers",
            "ship at sea",
        ),
    ),
    Recipe(
        "clock-ticking",
        "Ticking clock",
        objects.clock_ticking,
        ("ticking clock", "clock", "ticking", "clock in a room"),
    ),
    Recipe(
        "heartbeat",
        "Heartbeat",
        objects.heartbeat,
        ("heartbeat", "fearful heartbeat"),
    ),
    Recipe(
        "eerie",
        "Eerie atmosphere",
        moods.eerie,
        ("eerie", "haunted house", "eerie night", "eerie room", "eerie old", "churchyard at night"),
        has_moments=False,
    ),
    Recipe(
        "tense",
        "Tense atmosphere",
        moods.tense,
        ("tense", "tense house", "tense night", "tense room"),
        has_moments=False,
    ),
    Recipe(
        "dreamy",
        "Dreamy atmosphere",
        moods.dreamy,
        ("dreamy", "dreamy night", "dreamy garden", "dreamy room"),
        has_moments=False,
    ),
    Recipe(
        "melancholy",
        "Melancholy atmosphere",
        moods.melancholy,
        ("melancholy", "gloomy house", "gloomy room", "melancholy winter"),
        has_moments=False,
    ),
    Recipe(
        "magical",
        "Magical shimmer",
        moods.magical_shimmer,
        ("magical", "enchanted forest", "magical night", "enchanted garden"),
    ),
)

EVENTS = (
    Recipe(
        "distant-thunder",
        "Distant thunder",
        partial(weather.thunder, distance=0.8),
        ("distant thunder", "thunder", "rumbling thunder", "soft thunder"),
        loops=False,
        repeats_every_s=20,
    ),
    Recipe(
        "close-thunder",
        "Clap of thunder",
        partial(weather.thunder, distance=0.1),
        ("loud thunder overhead", "thunder", "peal of thunder", "crack of thunder", "storm"),
        loops=False,
    ),
    Recipe(
        "church-bell",
        "Church bell",
        objects.tower_bell,
        ("tolling church bell", "church bell", "bell", "tolling bell", "church clock striking"),
        loops=False,
        repeats_every_s=26,
        stroke_every_s=2.4,
    ),
    Recipe(
        "clock-striking",
        "Clock striking",
        objects.clock_stroke,
        ("striking clock", "clock bell"),
        loops=False,
        stroke_every_s=1.5,
    ),
    Recipe(
        "door-knock",
        "Knock on a door",
        objects.door_knock,
        ("knock on a door", "knock", "knock on wood"),
        loops=False,
    ),
    Recipe(
        "door-creak",
        "Creaking door",
        friction.door_creak,
        ("creaking door", "door opening", "old door"),
        loops=False,
        repeats_every_s=16,
    ),
    Recipe(
        "wood-creak",
        "Creaking boards",
        friction.wood_creak,
        ("creaking wood", "creaking", "creaking stairs", "creaking house", "groaning timbers"),
        loops=False,
        repeats_every_s=12,
    ),
    Recipe(
        "chains",
        "Rattling chains",
        metal.chains,
        ("rattling chains", "chains", "ghostly chains"),
        loops=False,
        repeats_every_s=14,
    ),
    Recipe(
        "footsteps",
        "Footsteps on wood",
        objects.footsteps,
        (
            "footsteps on wood",
            "footsteps",
            "walking",
            "footsteps on stairs",
            "footsteps in a hall",
            "footsteps in a room",
        ),
        loops=False,
        repeats_every_s=11,
    ),
    Recipe(
        "armour-crash",
        "Suit of armour falling",
        metal.armour_crash,
        (
            "falling armour on stone",
            "armour",
            "rattling armour",
            "armour breaking",
            "metal falling",
        ),
        loops=False,
    ),
    Recipe(
        "scrubbing",
        "Scrubbing a floor",
        friction.scrubbing,
        ("scrubbing wood", "scrubbing", "scrubbing stone"),
        loops=False,
        repeats_every_s=9,
    ),
    Recipe(
        "rustling-cloth",
        "Rustling cloth",
        friction.rustling_cloth,
        ("rustling cloth", "soft rustling cloth", "drawing a curtain"),
        loops=False,
        repeats_every_s=9,
    ),
    Recipe(
        "hunting-horns",
        "Hunting horns far away",
        horns.hunting_horns,
        ("distant hunting horn", "hunting horn", "hunt", "horn in a forest"),
        loops=False,
        repeats_every_s=24,
    ),
    Recipe(
        "ethereal-music",
        "Music from nowhere",
        moods.ethereal_music,
        ("dreamy music", "magical music", "eerie music", "dreamy distant music"),
        loops=False,
    ),
)
