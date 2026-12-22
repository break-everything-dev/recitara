"""Words that show that somebody speaks, and how.

Used to tell speech from quoted words, to find speakers without a language model, and to
direct lines from what the author wrote around them.
"""

import re
from dataclasses import dataclass, field

from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation

E, L, V = Emotion, Loudness, Vocalisation


@dataclass(frozen=True, slots=True)
class Hint:
    """What one word says about a delivery. ``None`` means: nothing."""

    emotion: Emotion | None = None
    intensity: float | None = None
    loudness: Loudness | None = None
    pace: float | None = None
    vocalisations: tuple[Vocalisation, ...] = field(default=())

    def apply(self, delivery: Delivery) -> Delivery:
        """Return ``delivery`` with everything this hint knows filled in."""
        known = {
            "emotion": self.emotion,
            "intensity": self.intensity,
            "loudness": self.loudness,
            "pace": self.pace,
        }
        update: dict[str, object] = {k: v for k, v in known.items() if v is not None}
        if self.vocalisations:
            merged = dict.fromkeys((*delivery.vocalisations, *self.vocalisations))
            update["vocalisations"] = tuple(merged)
        return delivery.model_copy(update=update)


_VERB_TABLE: tuple[tuple[str, Hint], ...] = (
    (
        "said|says|say|asked|asks|answered|answers|replied|replies|returned|rejoined|retorted|"
        "responded|inquired|enquired|queried|questioned|demanded|remarked|observed|added|adds|"
        "continued|continues|resumed|repeated|began|went on|proceeded|concluded|explained|"
        "stated|declared|announced|asserted|affirmed|protested|objected|insisted|urged|"
        "suggested|proposed|offered|admitted|confessed|acknowledged|agreed|assented|assured|"
        "told|warned|ordered|commanded|directed|interposed|interrupted|interjected|put in|"
        "broke in|struck in|chimed in|pursued|persisted|corrected|reminded|informed|reported|"
        "related|recited|quoted|read|thought|mused|reflected|wondered|reasoned|ventured|hinted|"
        "commented|noted|ejaculated|pronounced|greeted|prompted|countered|conceded|argued|"
        "boasted|promised|vowed|swore|prayed|drawled|grunted|mumbled",
        Hint(),
    ),
    ("cried|cries|exclaimed|called out", Hint(intensity=0.7, loudness=L.LOUD)),
    ("called", Hint(intensity=0.6, loudness=L.LOUD)),
    ("burst out", Hint(intensity=0.8, loudness=L.LOUD)),
    ("shouted", Hint(intensity=0.8, loudness=L.SHOUT)),
    ("yelled|shrieked", Hint(intensity=0.9, loudness=L.SHOUT)),
    ("screamed", Hint(E.AFRAID, 0.9, L.SHOUT)),
    ("roared|bellowed|thundered", Hint(E.ANGRY, 0.9, L.SHOUT)),
    ("stormed", Hint(E.ANGRY, 0.8, L.LOUD)),
    ("growled", Hint(E.ANGRY, 0.6)),
    ("snarled", Hint(E.ANGRY, 0.8)),
    ("snapped", Hint(E.ANGRY, 0.6, pace=1.1)),
    ("scolded", Hint(E.ANGRY, 0.5)),
    ("grumbled", Hint(E.ANGRY, 0.3, L.SOFT)),
    ("whispered|breathed", Hint(loudness=L.WHISPER)),
    ("hissed", Hint(E.TENSE, 0.7, L.WHISPER)),
    ("murmured|muttered", Hint(loudness=L.SOFT)),
    ("sneered|scoffed|mocked", Hint(E.SARCASTIC, 0.6)),
    ("jeered", Hint(E.SARCASTIC, 0.7, L.LOUD)),
    ("laughed|chuckled|giggled", Hint(E.AMUSED, 0.6, vocalisations=(V.LAUGHING,))),
    ("sobbed|wept", Hint(E.SAD, 0.8, vocalisations=(V.SOBBING,))),
    ("wailed", Hint(E.SAD, 0.9, L.LOUD, vocalisations=(V.SOBBING,))),
    ("lamented|moaned|groaned", Hint(E.SAD, 0.6)),
    ("complained", Hint(E.SAD, 0.4)),
    ("sighed", Hint(E.SAD, 0.4, L.SOFT, vocalisations=(V.SIGHING,))),
    ("whimpered", Hint(E.AFRAID, 0.7, L.SOFT, vocalisations=(V.TREMBLING,))),
    (
        "stammered|stuttered|faltered|quavered",
        Hint(E.AFRAID, 0.5, pace=0.9, vocalisations=(V.TREMBLING,)),
    ),
    ("gasped|panted", Hint(intensity=0.7, vocalisations=(V.PANTING,))),
    ("croaked|rasped", Hint(vocalisations=(V.HOARSE,))),
    ("pleaded|begged|entreated|besought", Hint(E.PLEADING, 0.7)),
    ("implored", Hint(E.PLEADING, 0.8)),
    ("sang", Hint(E.HAPPY, 0.5)),
)

SPEECH_PARTICIPLES = (
    "saying|crying|shouting|calling|calling out|exclaiming|whispering|murmuring|muttering|"
    "repeating|answering|replying|asking|adding|screaming|shrieking"
)
"""Announce speech when they stand right before it: ``shouting “Off with his head!”``."""

THOUGHT_VERBS = frozenset({"thought", "mused", "reflected", "wondered", "reasoned"})
"""Verbs for words that stay in somebody's head."""

_MANNER_TABLE: tuple[tuple[str, Hint], ...] = (
    ("angrily|furiously|in a rage", Hint(E.ANGRY, 0.8, L.LOUD)),
    ("fiercely|savagely|hotly", Hint(E.ANGRY, 0.8)),
    ("indignantly", Hint(E.ANGRY, 0.6)),
    ("crossly|irritably|petulantly|peevishly", Hint(E.ANGRY, 0.4)),
    ("impatiently|sharply|curtly", Hint(E.ANGRY, 0.4, pace=1.1)),
    ("contemptuously|scornfully|disdainfully", Hint(E.DISGUSTED, 0.6)),
    ("sarcastically|satirically|ironically|mockingly|drily|dryly", Hint(E.SARCASTIC, 0.6)),
    ("sternly|severely|coldly|icily|stiffly", Hint(E.SOLEMN, 0.6)),
    ("gravely|solemnly|seriously|earnestly|firmly", Hint(E.SOLEMN, 0.6)),
    ("calmly|coolly|evenly", Hint(E.NEUTRAL, 0.3)),
    ("meekly|humbly|apologetically", Hint(E.NEUTRAL, 0.3, L.SOFT)),
    ("bitterly", Hint(E.SAD, 0.6)),
    ("sadly|mournfully|sorrowfully|gloomily", Hint(E.SAD, 0.6, pace=0.9)),
    ("wearily|listlessly|faintly|weakly|feebly", Hint(E.SAD, 0.3, L.SOFT, 0.9)),
    ("in tears|tearfully|with tears", Hint(E.SAD, 0.8, vocalisations=(V.SOBBING,))),
    ("with a sigh|sighing", Hint(E.SAD, 0.4, vocalisations=(V.SIGHING,))),
    (
        "with a laugh|laughing|laughingly|with a chuckle",
        Hint(E.AMUSED, 0.6, vocalisations=(V.LAUGHING,)),
    ),
    ("smiling|with a smile|playfully|slyly", Hint(E.AMUSED, 0.4)),
    ("cheerfully|gaily|merrily|joyfully|brightly", Hint(E.HAPPY, 0.6)),
    ("eagerly|excitedly|enthusiastically", Hint(E.HAPPY, 0.7, pace=1.1)),
    ("triumphantly|exultantly", Hint(E.HAPPY, 0.8, L.LOUD)),
    ("gently|kindly|tenderly|lovingly|affectionately", Hint(E.TENDER, 0.6, L.SOFT)),
    ("nervously|anxiously|uneasily|timidly", Hint(E.AFRAID, 0.5)),
    ("fearfully|in terror|in alarm|with horror", Hint(E.AFRAID, 0.8)),
    (
        "trembling|tremulously|in a trembling voice",
        Hint(E.AFRAID, 0.6, vocalisations=(V.TREMBLING,)),
    ),
    ("in astonishment|in surprise|in amazement|in wonder", Hint(E.SURPRISED, 0.7)),
    ("imploringly|beseechingly|pleadingly", Hint(E.PLEADING, 0.7)),
    ("in a whisper", Hint(loudness=L.WHISPER)),
    ("softly|quietly|in an undertone|under his breath|under her breath", Hint(loudness=L.SOFT)),
    ("in a low voice|in a low tone", Hint(loudness=L.SOFT)),
    ("loudly|aloud|in a loud voice", Hint(loudness=L.LOUD)),
    ("at the top of his voice|at the top of her voice", Hint(None, 0.9, L.SHOUT)),
    ("hoarsely|huskily", Hint(vocalisations=(V.HOARSE,))),
    ("breathlessly|panting|out of breath", Hint(None, 0.7, vocalisations=(V.PANTING,))),
    ("slowly|deliberately|thoughtfully|dreamily", Hint(pace=0.85)),
    ("quickly|hurriedly|hastily|rapidly", Hint(pace=1.15)),
)

FOREIGN_SPEECH_VERBS = (
    # Enough to tell speech from tag in other languages. Forms that are also English words
    # (French "fit", "dis") are left out, because English books quote foreign ones.
    "dit|répondit|demanda|s'écria|s’écria|cria|murmura|reprit|ajouta|répliqua|continua|"
    "dijo|respondió|preguntó|contestó|exclamó|murmuró|gritó|añadió|repuso|replicó|dije|"
    "disse|rispose|chiese|esclamò|gridò|mormorò|domandò|aggiunse|replicò|"
    "respondeu|perguntou|exclamou|murmurou|gritou|acrescentou|"
    "sagte|fragte|antwortete|rief|flüsterte|erwiderte|"
    "powiedział|powiedziała|zapytał|zapytała|odparł|odparła|rzekł|rzekła|"
    "сказал|сказала|спросил|спросила|ответил|ответила|крикнул|крикнула|"
    "sade|svarade|frågade|spurte|svarte|sagde"
)


def _by_phrase(table: tuple[tuple[str, Hint], ...]) -> dict[str, Hint]:
    return {phrase: hint for phrases, hint in table for phrase in phrases.split("|")}


def _any_of(phrases: dict[str, Hint]) -> str:
    # Longest first, so that "called out" is not read as "called".
    ordered = sorted(phrases, key=len, reverse=True)
    return "|".join(phrase.replace(" ", r"\s+") for phrase in ordered)


_VERBS = _by_phrase(_VERB_TABLE)
_MANNERS = _by_phrase(_MANNER_TABLE)
SPEECH_VERB = re.compile(rf"\b(?:{_any_of(_VERBS)})\b", re.IGNORECASE)
"""Any way of saying "said"."""
MANNER = re.compile(rf"\b(?:{_any_of(_MANNERS)})\b", re.IGNORECASE)
"""Adverbs and set phrases that qualify a speech verb."""


def verb_hint(found: str) -> Hint:
    """Look up the text matched by ``SPEECH_VERB``."""
    return _VERBS[" ".join(found.lower().split())]


def manner_hint(found: str) -> Hint:
    """Look up the text matched by ``MANNER``."""
    return _MANNERS[" ".join(found.lower().split())]
