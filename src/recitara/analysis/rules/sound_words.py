"""Words that mean a sound can be heard, or a place that has a sound of its own.

Patterns are read case-insensitively. The wording of a sound is fixed per entry, so that
the same background carries on from one scene to the next instead of starting again.
"""

import re
from dataclasses import dataclass

from recitara.domain.script import Room


@dataclass(frozen=True, slots=True)
class SoundWord:
    """A pattern in the text and the sound it stands for."""

    pattern: re.Pattern[str]
    sound: str


@dataclass(frozen=True, slots=True)
class PlaceWord:
    """A pattern in the text and the room acoustics it implies."""

    pattern: re.Pattern[str]
    setting: str
    room: Room


def _sounds(table: str) -> tuple[SoundWord, ...]:
    rows = (row.split("=>") for row in table.strip().splitlines())
    return tuple(
        SoundWord(re.compile(rf"\b(?:{pattern.strip()})\b", re.IGNORECASE), sound.strip())
        for pattern, sound in rows
    )


CUES = _sounds(r"""
(?:peals?|claps?|crash|rolls?|rumbles?) of thunder|thunder (?:rolled|crashed|rumbled)  => thunder
(?:clank(?:ing|ed)?|rattl(?:e|ing|ed)) (?:of |his |her |their |the )?(?:\w+ )?(?:chains?|metal)  => rattling chains
(?:sound of |heard )(?:\w+ )?(?:footsteps|footfalls|steps)|footsteps (?:approached|echoed|sounded)  => footsteps
door (?:creaked|groaned)|creak(?:ing)? of (?:a|the) door|creaking door  => creaking door
door (?:slammed|banged)|slam(?:med)? (?:of )?(?:a |the )?(?:\w+ )?door  => door slamming
knock(?:ed|ing)? (?:loudly |softly |gently )?(?:at|on|upon) (?:the|his|her) (?:\w+ )?door|a (?:loud |gentle |sharp )?knock  => knocking on a door
clock (?:struck|chimed|boomed)|(?:midnight|twelve) (?:sounded|struck|began to boom)|stroke of (?:midnight|twelve)|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven) o'clock struck  => clock striking the hour
church bells? (?:rang|tolled)|(?:tolling|toll) of (?:a|the) bells?|bells? tolled  => church bell tolling
bell (?:rang|sounded|tinkled)|rang the bell|ringing of (?:a|the) bell  => bell ringing
(?:heard|sound of) (?:\w+ ){0,3}galloping|clatter of hoofs|hoof-?beats|hoofs (?:rang|clattered)  => horse galloping
carriage (?:rolled|rattled|drove) (?:up|away|past)|rattle of wheels|wheels (?:rattled|crunched)  => horse and carriage passing
owl (?:hooted|screeched)|hoot(?:ing)? of an owl  => owl hooting
raven croaked|crows? cawed|rooks cawed  => raven croaking
cock (?:crew|crowed)  => rooster crowing
(?:dogs?|hounds?) (?:barked|bayed|howled)|(?:baying|barking) of (?:a |the )?(?:dogs?|hounds?)  => dog barking in the distance
wol(?:f|ves) howled|howl(?:ing)? of (?:a |the )?wol(?:f|ves)  => wolf howling
nightingale (?:began to sing|sang)  => nightingale singing
birds (?:sang|were singing|began to sing)|singing of (?:the )?birds  => birds singing
(?:fearful|loud|terrible|tremendous|great|deafening) crash|heard a crash  => heavy crash
(?:glass|window) (?:shattered|smashed)|(?:crash|tinkle) of (?:breaking )?glass  => glass breaking
(?:pistol|gun|rifle)-?shot|report of a (?:pistol|gun|rifle)|shot rang out|fired (?:a|his|the) (?:\w+ )?(?:shot|pistol|gun|rifle)  => gunshot
(?:loud |heavy )?splash  => splash in water
rustl(?:e|ed|ing) (?:of |in )?(?:the )?(?:\w+ )?(?:leaves|fern|ferns|trees|branches|bushes)|(?:leaves|branches) rustled  => rustling leaves
fire (?:crackled|roared up)|crackling (?:of the )?fire  => fire crackling
whistle of (?:the|a) (?:train|engine)|train whistled  => train whistle
(?:burst|round|thunder|storm) of applause|applauded loudly  => applause
""")  # noqa: E501
"""Sounds that happen once, at the word that mentions them."""

BEDS = _sounds(r"""
(?:violent |heavy |raging |great )?storm(?: of rain)? (?:raged|came on|broke|burst)|rain and storm  => heavy rain and wind
rain (?:fell|beat|poured|pattered|lashed|came down|was falling)|(?:pouring|driving|heavy|steady) rain|drops of rain  => steady rain
wind (?:howled|moaned|roared|whistled|wailed|blew|wandered moaning)|howling (?:of the )?wind  => wind howling around a house
(?:in|into|through) (?:the|a) (?:\w+ )?(?:forest|woods?|pine-?woods?)  => forest with light wind and birds
(?:waves|surf|breakers) (?:broke|beat|crashed|lapped)|sound of the (?:sea|waves)|on (?:the )?(?:deck|beach|shore)  => sea waves
(?:log |great |bright |cheerful )?fire (?:burned|burnt|blazed|glowed|was blazing|crackled)|(?:sat|seated|sitting|standing) (?:by|before|round) (?:the|a) (?:\w+ )?fire  => fireplace crackling softly
(?:crowded|busy|noisy) (?:street|streets|market|square)  => busy street with voices
(?:crowded|noisy) (?:inn|tavern|room|hall)|roar of (?:voices|conversation)  => murmuring crowd indoors
(?:river|stream|brook) (?:ran|rushed|flowed|murmured|babbled)|bank of the (?:river|stream)  => running stream
clock ticked|ticking of (?:a|the) clock  => clock ticking
(?:crickets|cicadas|grasshoppers) (?:chirped|sang)|chirping of (?:the )?(?:crickets|insects)  => night crickets
""")  # noqa: E501
"""Sounds that run on behind a scene."""

PLACES = tuple(
    PlaceWord(re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), setting, room)
    for pattern, setting, room in (
        (r"church|cathedral|chapel|abbey|crypt", "a church", Room.CHURCH),
        (r"cave|cavern|dungeon|tunnel|vault", "a vault or cave", Room.CAVE),
        (r"(?:entrance-|great |dining-)?hall|corridor|staircase", "a hall or corridor", Room.HALL),
        (r"library|drawing-room|ball-?room|dining-room|saloon", "a large room", Room.LARGE_ROOM),
        (r"bedroom|bed-?chamber|study|parlour|kitchen|cottage|cabin", "a room", Room.SMALL_ROOM),
        (
            r"garden|park|forest|wood|woods|field|meadow|street|road|avenue|hill|moor|churchyard|"
            r"lawn|beach|shore|river|deck",
            "outdoors",
            Room.OUTDOORS,
        ),
    )
)
