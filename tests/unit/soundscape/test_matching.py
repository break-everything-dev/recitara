"""Descriptions as novelists and language models write them, and what should answer them."""

import pytest

from recitara.soundscape import vocabulary
from recitara.soundscape.catalogue import RecordingShop, load_catalogue
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.matching import THRESHOLD, concepts
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import Sound
from recitara.soundscape.synth import synthetic_sounds


@pytest.fixture(scope="module")
def everything(tmp_path_factory: pytest.TempPathFactory) -> list[Sound]:
    folder = tmp_path_factory.mktemp("sounds")
    shelf = Shelf(folder)
    shop = RecordingShop(folder, shelf, allow_download=False)
    return [*shop.sounds(load_catalogue()), *synthetic_sounds(shelf)]


def chosen(sounds: list[Sound], description: str, *, loop: bool) -> str:
    """The ids that ``find`` would play, without loading any audio."""
    library = MatchingLibrary(sounds, Shelf(None))  # type: ignore[arg-type]
    return "+".join(sound.id for sound in library.choose(description, loop=loop))


BEDS = {
    # The Canterville Ghost, more or less.
    "a storm of rain": "rain-heavy",
    "high wind": "wind-",
    "the wind howling round the old house": "wind-howling|wind-around-house",
    "an old library with a fire": "fire-hearth",
    "a garden at dusk with a nightingale singing": "blackbird",
    "eerie old house at night": "synthetic:eerie",
    "a ruined chapel, dripping water": "cave-|grotto",
    "graveyard at midnight": "synthetic:eerie",
    # Weather
    "soft rain on the windows": "rain-on-window|rain-gusting-on-window",
    "rain pattering on the roof of the attic": "rain-in-attic|rain-on-roof",
    "distant rumbling thunder": "thunder-distant|thunder-roll",
    "hailstorm drumming on the roof": "rain-on-roof",
    "forest wind and rustling leaves": "wind-in-leaves",
    # Water
    "waves breaking on a beach": "sea-",
    "the sullen roar of the sea": "sea-",
    "babbling brook in the woods": "stream-brook",
    "creaking ship's timbers and the sea": "synthetic:ship-creaking",
    "boats in the harbour": "boats-at-mooring",
    # Creatures
    "crickets on a summer night": "crickets-night",
    "birdsong on a spring morning in the garden": "birds-park-lane",
    "peaceful English countryside in summer": "skylark|birds-",
    "crows cawing over a churchyard": "crow",
    "an owl hooting in the distance": "owl",
    "farmyard at dawn": "farmyard",
    # People and places
    "low murmur of voices in the next room": "audience-murmuring",
    "dinner party chatter": "audience-murmuring",
    "busy market square": "crowd-large",
    "hansom cab clattering down a cobbled street": "horse-cab",
    "railway station, a steam train waiting": "train-steam",
    "quiet drawing room": "synthetic:room-tone",
    "a great stone church, hushed": "synthetic:hall-tone",
    "ticking grandfather clock": "clock-",
    "crackling fireplace": "fire-",
    # Moods
    "sinister, ghostly atmosphere": "synthetic:eerie",
    "tense": "synthetic:tense",
    "a dreamlike haze": "synthetic:dreamy",
    "melancholy autumn afternoon": "synthetic:melancholy",
    "enchanted forest": "synthetic:magical",
    "my heart pounding in fear": "synthetic:heartbeat",
}

EVENTS = {
    "a fearful peal of thunder": "thunder-",
    "the clank of chains": "chain-dropped",
    "creaking wainscoting": "wood-creaking",
    "the clock struck eleven": "clock-striking",
    "an owl hooted": "owl",
    "a church bell tolling": "church-bell",
    "three sharp knocks at the door": "door-knock",
    "a heavy door slams shut": "door-slam",
    "the door creaked open": "door-creaking|hinge",
    "the churchyard gate creaked": "cemetery-gate",
    "key turning in the lock": "lock",
    "footsteps on the stairs": "footsteps-stairs",
    "steps crunching on gravel": "footsteps-gravel",
    "a pistol shot": "gunshot",
    "cannon fire": "cannon",
    "breaking glass": "glass-breaking",
    "a gust of wind": "wind-",
    "horse galloping past": "horse-galloping",
    "carriage wheels on the gravel": "horse-carriage-arch|horse-cab",
    "train whistle far away": "train-whistle-distant",
    "swords clashing": "sword-clash",
    "turning the page of a book": "newspaper",
    "a wolf howling in the hills": "wolf-howl",
    "the cock crowed at daybreak": "rooster",
}


@pytest.mark.parametrize(("description", "expected"), BEDS.items())
def test_scenes_get_a_fitting_bed(everything: list[Sound], description: str, expected: str) -> None:
    answer = chosen(everything, description, loop=True)
    assert answer.startswith(tuple(expected.split("|"))), answer


@pytest.mark.parametrize(("description", "expected"), EVENTS.items())
def test_mentions_get_a_fitting_event(
    everything: list[Sound], description: str, expected: str
) -> None:
    answer = chosen(everything, description, loop=False)
    assert answer.startswith(tuple(expected.split("|"))), answer


@pytest.mark.parametrize(
    "description",
    [
        "silence",
        "dead silence fell",
        "voices whispering in Latin",
        "a ghostly voice cried out",
        "a child's laughter",
        "a groan from the wounded man",
        "a violin playing a waltz",
        "the church organ",
        "dragon roaring",
        "spaceship engine hum",
        "oppressive heat",
        "snow falling silently",
        "the heart of the city",
        "",
        "…",
    ],
)
@pytest.mark.parametrize("loop", [True, False])
def test_nothing_is_better_than_something_absurd(
    everything: list[Sound], description: str, loop: bool
) -> None:
    assert chosen(everything, description, loop=loop) == ""


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("the thunder of hooves", "horse"),
        ("a storm of applause", "applause"),
        ("a shower of sparks", ""),
        ("peals of laughter from the audience", "audience-laughing"),
        ("the leaves whispered in the breeze", "wind-in-leaves|synthetic:rustling-leaves"),
        ("no wind, only crickets", "crickets"),
        ("no sound but the ticking of a clock", "clock-ticking|clock-grandfather"),
    ],
)
def test_figures_of_speech_are_not_taken_literally(
    everything: list[Sound], description: str, expected: str
) -> None:
    answer = chosen(everything, description, loop=False)
    assert answer.startswith(tuple(expected.split("|"))), answer
    assert bool(answer) == bool(expected)


def test_two_audible_things_are_layered(everything: list[Sound]) -> None:
    answer = chosen(everything, "rain beating on the window, a clock ticking", loop=True)
    assert "rain" in answer
    assert "clock" in answer
    assert answer.count("+") == 1


def test_one_recording_of_both_beats_a_mixture(everything: list[Sound]) -> None:
    assert chosen(everything, "frogs and crickets in the swamp", loop=True) == "frogs-swamp"


def test_a_mood_is_never_an_event(everything: list[Sound]) -> None:
    assert chosen(everything, "eerie", loop=False) == ""


def test_offline_there_is_still_an_answer_for_the_weather(everything: list[Sound]) -> None:
    offline = [sound for sound in everything if sound.synthetic]
    for description in ("rain and wind", "distant thunder", "waves on the shore", "a log fire"):
        assert chosen(offline, description, loop=True), description


def test_no_word_belongs_to_two_groups() -> None:
    tables = (
        vocabulary.SOUNDS,
        vocabulary.OBJECTS,
        vocabulary.MATERIALS,
        vocabulary.ACTIONS,
        vocabulary.PLACES,
        vocabulary.MOODS,
        vocabulary.TIMES,
        vocabulary.QUALITIES,
        vocabulary.UNAVAILABLE,
        vocabulary.IGNORED,
    )
    words = [word for table in tables for word in table.split()]
    assert sorted(words) == sorted(set(words))


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Rattling Chains", "the clank of a chain"),
        ("knocking at the door", "a knock on a door"),
        ("church_bell_tolling", "the church’s bells tolled"),
        ("wolves", "a wolf"),
        ("rain drips steadily", "dripping rain"),
        ("bagpipes", "a bagpipe"),
    ],
)
def test_wording_does_not_matter(one: str, other: str) -> None:
    assert concepts(one) == concepts(other)


def test_every_tag_finds_its_own_recording() -> None:
    """A tag with a word the vocabulary drops or misreads would never match anything."""
    for recording in load_catalogue():
        for tag in recording.tags:
            assert concepts(tag), f"{recording.id}: “{tag}” means nothing"
    assert 0 < THRESHOLD < 0.5  # one of two equal halves must be enough to be layered
