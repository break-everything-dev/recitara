"""Words that mean a sound can be heard now. Where a scene is set: see ``places``.

Patterns are read case-insensitively. The wording of a sound is fixed per entry, so that
the same background carries on from one scene to the next instead of starting again.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SoundWord:
    """A pattern in the text and the sound it stands for."""

    pattern: re.Pattern[str]
    sound: str
    indoors: str = ""
    """What is heard of it inside a house, if that is different."""


def _sounds(table: str) -> tuple[SoundWord, ...]:
    """One sound per line: ``pattern => sound``, or ``pattern => outdoors => indoors``."""
    rows = ([part.strip() for part in row.split(" => ")] for row in table.strip().splitlines())
    return tuple(
        SoundWord(re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), *sounds)
        for pattern, *sounds in rows
    )


CUES = _sounds(r"""
(?:peals?|claps?|crash|rolls?|rumbles?|growl) of thunder|thunder (?:\w+ly )?(?:rolled|crashed|rumbled|grumbled|growled|muttered|boomed|cracked|echoed|pealed|broke|shook)|it thundered => thunder
(?:clank(?:ing|ed)?|rattl(?:e|ing|ed)) (?:of |his |her |their |the )?(?:\w+ )?(?:chains?|metal) => rattling chains
(?:sound of |heard )(?:\w+ )?(?:footsteps|footfalls|steps)|footsteps (?:\w+ly )?(?:approached|echoed|sounded|came) => footsteps
(?:door|gate|hinges) (?:\w+ly )?(?:creaked|groaned)|creak(?:ing)? of (?:a|the) (?:door|gate)|creaking (?:door|gate) => creaking door
(?:stairs?|floor|floorboards?|boards?) (?:\w+ly )?creaked => wood creaking
door (?:slammed|banged)|slam(?:med)? (?:of )?(?:a |the )?(?:\w+ )?door => door slamming
knock(?:ed|ing)? (?:loudly |softly |gently )?(?:at|on|upon) (?:the|his|her) (?:\w+ )?door|a (?:loud |gentle |sharp )?knock => knocking on a door
church clock (?:struck|chimed|boomed) => church bell striking the hour
clock (?:struck|chimed|boomed)|(?:midnight|twelve) (?:sounded|struck|began to boom)|stroke of (?:midnight|twelve)|o['’]clock struck => clock striking the hour
church bells? (?:rang|tolled|pealed)|(?:tolling|toll) of (?:a|the) bells?|bells? tolled => church bell tolling
bell (?:rang|sounded|tinkled|jingled)|rang the bell|ringing of (?:a|the) bell => bell ringing
(?:heard|sound of) (?:\w+ ){0,3}galloping|clatter of hoofs|hoof-?beats|hoofs (?:rang|clattered)|galloped (?:up|away|past) => horse galloping
horses? (?:neighed|whinnied|snorted) => horse neighing
carriage (?:rolled|rattled|drove) (?:up|away|past)|rattle of wheels|wheels (?:rattled|crunched) => horse and carriage passing
owls? (?:\w+ly )?(?:hooted|screeched|called|cried)|hoot(?:ing)? of an owl => owl hooting
raven croaked|crows? cawed|rooks cawed => crow cawing
gulls? (?:cried|screamed|called|wheeled screaming)|cry of (?:a |the )?gulls? => gulls crying
cock (?:crew|crowed) => rooster crowing
(?:dogs?|hounds?) (?:\w+ly )?(?:barked|bayed|howled)|(?:baying|barking) of (?:a |the )?(?:dogs?|hounds?) => dog barking in the distance
wol(?:f|ves) howled|howl(?:ing)? of (?:a |the )?wol(?:f|ves) => wolf howling
nightingale (?:began to sing|sang) => nightingale singing
(?:twig|branch|stick) (?:snapped|cracked|broke)|(?:snap|crack) of a (?:twig|branch|stick) => twig snapping
(?:fearful|loud|terrible|tremendous|great|deafening) crash|heard a crash|with a crash => heavy crash
(?:glass|window|bottle) (?:shattered|smashed)|(?:crash|tinkle) of (?:breaking )?glass => glass breaking
(?:pistol|gun|rifle)-?shot|report of a (?:pistol|gun|rifle)|shot rang out|fired (?:a|his|her|the) (?:\w+ )?(?:shot|pistol|gun|rifle) => gunshot
(?:loud |heavy |great )?splash => splash in water
(?:trains?|engine|locomotive) whistled|whistle of (?:the|a) (?:train|engine) => train whistle
(?:swords?|blades?) (?:clashed|rang)|clash of (?:swords?|steel|blades) => swords clashing
(?:burst|round|thunder|storm) of applause|applauded loudly => applause
""")  # noqa: E501
"""Sounds that happen once, at the word that mentions them."""

WEATHER = _sounds(r"""
(?:violent |heavy |raging |great )?storm(?: of rain)? (?:raged|came on|broke|burst|howled)|rain and storm|(?:in|through) the storm => heavy rain and wind => rain and wind against the windows
rain (?:\w+ )?(?:fell|beat|poured|pattered|lashed|came down|was falling|began|drummed|streamed|started)|began to rain|(?:it|it was) rain(?:ed|ing)|(?:pouring|driving|heavy|steady|pelting) rain|(?:in|through) the rain => steady rain => rain on the windows
drops of rain|(?:light|fine|thin|gentle) rain|drizzl(?:e|ed|ing) => light rain => light rain on the windows
wind (?:\w+ly )?(?:howled|moaned|roared|whistled|wailed|blew|rose|shrieked|wandered moaning)|howling (?:of the )?wind|(?:high|bitter|cold|strong) wind (?:swept|blew) => howling wind => wind howling around a house
""")  # noqa: E501
"""Weather lasts until the text says it is over, or until another time or place."""

WEATHER_ENDS = re.compile(
    r"\b(?:rain|storm|wind|thunder|snow|drizzle)\s+(?:had\s+|has\s+|at last\s+)?(?:stopped|ceased|"
    r"died|dropped|passed|abated|was over|had gone)\b|\bstopped raining\b|"
    r"\bsky\s+(?:had\s+)?cleared\b",
    re.IGNORECASE,
)

LASTING = _sounds(r"""
(?:log |great |bright |cheerful |roaring )?fire (?:burned|burnt|blazed|glowed|roared|was blazing|was burning|crackled)|(?:sat|seated|sitting|standing|stood) (?:by|before|round|beside) (?:the|a) (?:\w+ )?fire|crackling (?:of the )?fire|by the fireside => fireplace crackling softly
(?:crowded|noisy) (?:room|hall|street|streets|market|square)|(?:roar|hum|buzz) of (?:voices|conversation) => murmuring crowd
clock ticked|ticking of (?:a|the) clock => clock ticking
(?:crickets|cicadas|grasshoppers) (?:chirped|sang)|chirping of (?:the )?(?:crickets|insects) => crickets at night
""")  # noqa: E501
"""Other sounds that go on behind a scene once they have been mentioned."""

DARK = re.compile(
    r"\b(?:(?:that|at|by|the|into the|in the|of the) (?:\w+ )?night|midnight|nightfall|dusk|"
    r"twilight|moon(?:light|lit)?|stars|after dark|(?:in|into|through) the dark(?:ness)?)\b",
    re.IGNORECASE,
)
LIGHT = re.compile(
    r"\b(?:morning|dawn|daybreak|daylight|sunrise|noon|midday|afternoon|sunshine|sunlight)\b",
    re.IGNORECASE,
)
