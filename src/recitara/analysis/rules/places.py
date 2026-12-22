"""Places a scene can be set in, the words that give them away, and what is heard there."""

import re
from dataclasses import dataclass

from recitara.domain.script import Room


@dataclass(frozen=True, slots=True)
class Place:
    """Somewhere with acoustics and, often, a background of its own."""

    setting: str
    room: Room
    name: re.Pattern[str]
    """Words for the place itself."""
    things: re.Pattern[str] | None = None
    """Words for what is found there. One proves nothing, several do."""
    by_day: tuple[str, ...] = ()
    by_night: tuple[str, ...] = ()
    stirs: re.Pattern[str] | None = None
    """Words that draw attention to the first background sound."""

    @property
    def is_outdoors(self) -> bool:
        """Whether weather falls on people's heads here, rather than on the windows."""
        return self.room is Room.OUTDOORS


def _words(pattern: str) -> re.Pattern[str]:
    # A wood-pigeon does not make a wood, nor a hall-porter a hall.
    return re.compile(rf"(?<![\w-])(?:{pattern})(?![\w-])", re.IGNORECASE)


LEAVES = _words(
    r"(?:leaves|branches|boughs|trees|ferns?) (?:\w+ly )?"
    r"(?:rustled|whispered|stirred|sighed|shivered|swayed|murmured)|"
    r"rustl(?:e|ing) (?:of |in )?(?:the )?(?:\w+ )?(?:leaves|ferns?|trees|branches|bushes|wood)|"
    r"(?:rustling|whispering) (?:leaves|ferns?|trees|branches|bushes)"
)
_WAVES = _words(
    r"(?:waves|surf|breakers|sea|tide) (?:\w+ly )?"
    r"(?:broke|beat|crashed|lapped|roared|thundered|murmured|boomed)|"
    r"(?:sound|roar|murmur|crash) of the (?:sea|waves|surf|breakers)"
)
_WATER = _words(
    r"(?:river|stream|brook|water) (?:\w+ly )?(?:rushed|murmured|babbled|gurgled|roared|splashed)|"
    r"(?:sound|murmur|roar|rush) of (?:the )?(?:river|stream|brook|water)"
)
_VOICES = _words(r"(?:roar|hum|buzz|murmur) of (?:voices|conversation|talk)")

PLACES = (
    Place(
        "in a forest",
        Room.OUTDOORS,
        _words(
            r"forests?|woods|woodlands?|pine-?woods?|thickets?|glades?|undergrowth|"
            r"wood(?! (?:fire|pile|stove|and|or))(?<!of wood)"
        ),
        _words(
            r"trees?|(?:beech|pine|oak|fir)-?trees|oaks|pines|beeches|ferns?|brambles|moss|"
            r"leaves|branches|boughs|twigs?|brushwood|squirrels?"
        ),
        by_day=("wind in the leaves of a forest", "birds in a forest"),
        by_night=("wind in the leaves of a forest", "crickets at night"),
        stirs=LEAVES,
    ),
    Place(
        "by the sea",
        Room.OUTDOORS,
        _words(
            r"sea(?! of)(?<!a sea)|ocean|beach|sea-?shore|shore|harbour|quay|pier|jetty|"
            r"on deck|the deck|aboard|cliffs?"
        ),
        _words(r"waves|surf|tide|sails?|masts?|sailors?|gulls?|anchor|boats?|sands?|pebbles"),
        by_day=("waves breaking on the shore",),
        by_night=("waves breaking on the shore",),
        stirs=_WAVES,
    ),
    Place(
        "by a river",
        Room.OUTDOORS,
        _words(r"rivers?|stream(?! of)|brook|river-?(?:bank|side)|mill-?race"),
        _words(r"bridge|ferry|reeds|raft|current|banks?|willows?"),
        by_day=("stream running over stones",),
        by_night=("stream running over stones",),
        stirs=_WATER,
    ),
    Place(
        "in a garden",
        Room.OUTDOORS,
        _words(r"gardens?|orchard|lawns?|park|meadows?|fields?|terrace|lanes?"),
        _words(r"flowers?|roses?|grass|hedges?|shrubs?|bees|butterfl(?:y|ies)"),
        by_day=("birds in a garden",),
        by_night=("crickets at night",),
        stirs=_words(r"(?:birds|thrush|blackbird|lark) (?:sang|were singing|began to sing)"),
    ),
    Place(
        "in a street",
        Room.OUTDOORS,
        _words(r"streets?|pavement|market-?place|market square|alley"),
        _words(r"shops?|passers-by|crowds?|carriages?|cabs?|carts?|lamp-?posts?|traffic"),
        by_day=("people in a busy street",),
        stirs=_VOICES,
    ),
    Place(
        "in open country",
        Room.OUTDOORS,
        _words(r"moors?|heath|hills?|hillsides?|mountains?|prairie|desert|cliff-?top"),
        _words(r"heather|rocks?|ridge|summit|slopes?|snow"),
        by_day=("wind over open country",),
        by_night=("wind over open country",),
        stirs=_words(r"wind (?:blew|howled|moaned|whistled|swept|rose|roared)"),
    ),
    Place(
        "in a churchyard",
        Room.OUTDOORS,
        _words(r"churchyard|graveyard|cemetery|burial-?ground"),
        _words(r"graves?|tombs?|tombstones?|yews?|yew-tree|coffin|hearse"),
        by_day=("wind in the leaves of old trees",),
        by_night=("wind in the leaves of old trees",),
        stirs=LEAVES,
    ),
    Place(
        "in a tavern",
        Room.LARGE_ROOM,
        _words(r"taverns?|inn|ale-?house|public-?house|tap-?room|bar-?room|saloon|pub"),
        _words(r"mugs?|tankards?|ale|beer|landlord|innkeeper|drinkers|barmaid"),
        by_day=("murmuring crowd in a tavern",),
        by_night=("murmuring crowd in a tavern",),
        stirs=_VOICES,
    ),
    Place(
        "in a cave",
        Room.CAVE,
        _words(r"caves?|caverns?|dungeons?|crypt|vaults?|tunnels?"),
        _words(r"stalactites?|torch(?:es)?|dripping|damp"),
        by_day=("water dripping in a cave",),
        by_night=("water dripping in a cave",),
    ),
    Place(
        "in a church",
        Room.CHURCH,
        _words(r"church(?! (?:clock|bells?|tower|steeple|spire))|cathedral|chapel|abbey"),
        _words(r"altar|pews?|pulpit|aisle|nave|organ|choir|congregation"),
    ),
    Place(
        "in a hall or corridor",
        Room.HALL,
        _words(r"(?:entrance-?)?hall|corridors?|passages?|staircases?|stairs|landing|gallery"),
    ),
    Place(
        "in a large room",
        Room.LARGE_ROOM,
        _words(r"library|drawing-?room|ball-?room|dining-?room|court-?room|theatre|classroom"),
        _words(r"chandeliers?|piano|curtains?|carpets?|sofas?|bookshelves"),
    ),
    Place(
        "in a room",
        Room.SMALL_ROOM,
        _words(
            r"bed-?rooms?|(?:bed-?)?chamber|study|parlour|kitchen|cottage|cabin|attic|nursery|"
            r"office|sitting-?room|living-?room|hut|room|house|home"
        ),
        _words(r"beds?|table|chairs?|armchair|lamp|fireplace|hearth|windows?|desk|fireside"),
    ),
)
"""From the most telling to the most ordinary; that order decides a draw."""
