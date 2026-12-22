"""What words in a character sketch say about a voice.

Plain tables, so that a casting decision can be argued with and changed without touching
any logic.
"""

import re
from dataclasses import dataclass

from recitara.domain.voice import Gender, Timbre


@dataclass(frozen=True, slots=True)
class Clue:
    """Words, and which way they pull a voice."""

    words: str
    """Alternatives for a regular expression, matched as whole words."""
    pitch: float = 0.0
    pace: float = 0.0
    energy: float = 0.0
    timbre: tuple[Timbre, ...] = ()
    voice_only: bool = False
    """True for words that mean something else unless a voice is being described: a 'deep'
    voice is low, a 'deep' thinker is not."""
    identity: bool = False
    """True for nouns that only count when they say who the character is, not whom they
    meet: 'a ghost', but not 'warns the family of the ghost'."""

    @property
    def pattern(self) -> re.Pattern[str]:
        """The words as a compiled expression. ``re`` caches it."""
        return re.compile(rf"\b(?:{self.words})\b", re.IGNORECASE)


T = Timbre
TEMPERAMENT = (
    # How a voice is described
    Clue("low|low-pitched|deep|bass|baritone", pitch=-0.5, timbre=(T.DARK,), voice_only=True),
    Clue("high|high-pitched|piping|treble|falsetto",
         pitch=0.5, timbre=(T.BRIGHT,), voice_only=True),
    Clue("shrill|screech\\w*|piercing|squeaky|strident", pitch=0.5, energy=0.1, timbre=(T.SHRILL,)),
    Clue("booming|stentorian|thunder\\w*|bellow\\w*|resonant", -0.35, -0.02, 0.2, (T.BOOMING,)),
    Clue("gruff|rough|hoarse|husky|grating|gravelly|growl\\w*|raspy|rasping|surly",
         -0.3, 0, 0, (T.GRAVELLY,)),
    Clue("whisper\\w*|breathy|breathless|airy", energy=-0.1, timbre=(T.BREATHY,)),
    Clue("nasal|whin\\w+|reedy|twang|querulous|sneering", pitch=0.15, timbre=(T.NASAL,)),
    Clue("thin|weak|faint|feeble|frail|quaver\\w*|tremulous", 0.15, -0.04, -0.15, (T.THIN,)),
    Clue("crisp|clipped|precise|sharp|brisk|exact|prim", 0, 0.03, 0.05, (T.CRISP,)),
    Clue("soft|softly|quiet|hushed", pitch=0.0, energy=-0.12, timbre=(T.SOFT,)),
    Clue("smooth|silky|suave|oily|unctuous|persuasive|velvety|melodious|musical",
         timbre=(T.SMOOTH,)),
    Clue("hollow|sepulchral|ghostly|spectral|unearthly", -0.3, -0.08, 0, (T.HOLLOW, T.DARK)),
    Clue("ghost|spectre|phantom|apparition", -0.3, -0.08, 0, (T.HOLLOW, T.DARK), identity=True),
    Clue("crack\\w+|creak\\w*|croak\\w*|wizened|withered|toothless", 0, -0.06, -0.05, (T.CREAKY,)),
    Clue("clear|ringing|silvery|bell-like", timbre=(T.BRIGHT,), voice_only=True),
    Clue("slow|slowly|drawl\\w*|deliberate|measured|unhurried", pace=-0.12),
    Clue("quick|quickly|rapid|rapidly|fast|hurried|breakneck", pace=0.12, energy=0.05),
    Clue("loud|loudly", energy=0.2, timbre=(T.BOOMING,), voice_only=True),
    Clue("monotonous|flat|toneless|expressionless", energy=-0.2, voice_only=True),
    # What someone is like
    Clue("mysterious|enigmatic|uncanny|eerie|ominous|sinister|oracular|prophetic",
         -0.25, -0.1, -0.05, (T.DARK, T.HOLLOW)),
    Clue("oracle|prophet\\w*|seer|witch|sibyl|crone|hag", -0.2, -0.1, -0.05, (T.DARK, T.CREAKY),
         identity=True),
    Clue("solemn|grave|stately|dignified|majestic|ponderous|pompous|formal|old-fashioned|quaint",
         -0.1, -0.07),
    Clue("stern|severe|strict|commanding|imperious|haughty|proud|cold|austere",
         -0.15, 0, 0.08, (T.CRISP,)),
    Clue("warm|kind|kindly|motherly|fatherly|affectionate|good-natured|genial|benevolent",
         timbre=(T.WARM,)),
    Clue("gentle|tender|sweet|innocent|modest|meek|mild", 0.05, -0.02, -0.08, (T.SOFT, T.WARM)),
    Clue("shy|timid|bashful|nervous|anxious|fearful|frightened", 0.12, 0.05, -0.08, (T.SOFT,)),
    Clue("cheerful|merry|playful|lively|jolly|bright|sunny|gay|vivacious|spirited|high-spirited",
         0.12, 0.06, 0.2, (T.BRIGHT,)),
    Clue("mischievous|impish|cheeky|boisterous|rowdy|naughty", 0.12, 0.1, 0.3, (T.BRIGHT,)),
    Clue("energetic|enthusiastic|eager|excitable|impetuous|hot-headed|passionate|hearty",
         0, 0.07, 0.22),
    Clue("practical|matter-of-fact|businesslike|sensible|no-nonsense|confident",
         0, 0.03, 0.05, (T.CRISP,)),
    Clue("sad|melancholy|mournful|weary|tired|sorrowful|gloomy|languid|listless",
         -0.1, -0.08, -0.18),
    Clue("calm|composed|serene|placid|unruffled|patient", -0.05, -0.04, -0.08, (T.SMOOTH,)),
    Clue("angry|furious|irritable|bad-tempered|fierce|savage|violent|cruel",
         -0.15, 0.03, 0.18, (T.GRAVELLY,)),
    Clue("sly|cunning|crafty|insinuating|scheming", 0, -0.03, 0, (T.SMOOTH, T.NASAL)),
    Clue("stout|fat|portly|burly|huge|giant|massive|big|enormous", -0.25),
    Clue("tiny|slight|slender|petite", 0.12),
    Clue("vulgar|coarse|drunk\\w*", -0.05, 0, 0.08, (T.GRAVELLY,)),
)  # fmt: skip

_MALE = (
    "man|men|boy|boys|gentleman|lad|fellow|husband|father|son|brother|uncle|nephew|grandfather|"
    "grandson|king|prince|duke|earl|baron|count|lord|sir|mr|mister|master|widower|monk|priest|"
    "butler|footman|coachman|sailor|soldier|policeman|schoolboy|bachelor|rector|vicar|bishop|"
    "monsieur|abbot|wizard|captain|colonel|general|major|sergeant|admiral|groom|papa|dad|esquire"
)
_FEMALE = (
    "woman|women|girl|girls|lady|lass|wife|mother|daughter|sister|aunt|niece|grandmother|"
    "granddaughter|queen|princess|duchess|countess|baroness|mrs|miss|ms|madam|madame|mistress|"
    "widow|nun|housekeeper|housemaid|maid|governess|nurse|seamstress|schoolgirl|spinster|witch|"
    "mademoiselle|abbess|hostess|crone|matron|bride|mamma|mama|mum"
)
GENDER_WORDS = {Gender.MALE: _MALE, Gender.FEMALE: _FEMALE}
"""Titles, kinship and, for older books, occupations. Matched as whole words."""

GENDER_PRONOUNS = {Gender.MALE: "he|him|his|himself", Gender.FEMALE: "she|her|hers|herself"}


def _names(text: str) -> frozenset[str]:
    return frozenset(text.split())


FIRST_NAMES = {
    Gender.MALE: _names(
        "albert alexander alfred andrew anthony arthur ben benjamin bob charles charlie david "
        "edmund edward ernest francis frank fred frederick george harold harry henry herbert "
        "hugh jack jacob james jim joe john joseph lawrence leonard louis mark martin matthew "
        "michael nicholas oliver oscar patrick paul percy peter philip ralph richard robert "
        "roger rupert samuel sam sebastian sidney simon stephen theodore thomas tom victor "
        "walter william will"
    ),
    Gender.FEMALE: _names(
        "ada agatha agnes alice amelia amy anna anne beatrice bella catherine cecily "
        "charlotte clara constance daisy dorothy edith eleanor eliza elizabeth ellen elsie "
        "emily emma ethel eva fanny florence flora frances georgina gertrude grace hannah "
        "harriet helen isabel isabella jane jenny jessie joan julia kate laura lily louisa "
        "lucy lydia mabel margaret maria marian martha mary maud mildred nancy nelly olive "
        "rachel rebecca rose ruth sarah sophia susan sybil sylvia violet virginia winifred"
    ),
}

EXPLICIT_AGE = re.compile(
    r"\b(?:aged?|age of|about|is|was|turned|nearly|only)\s+"
    r"(?:(?:now|only|about|nearly|almost|just|already|over|barely)\s+)?(?P<years>\d{1,2})\b"
    r"(?=\s*(?:$|[^\w\s%]|(?:years\sold|now|or|and|when|but|then|this|last|next|with)\b))"
    r"|\b(?P<old>\d{1,2})[\s-]years?[\s-]old\b"
    r"|\bin (?:his|her|their) (?:(?:early|mid|late)[\s-])?(?P<decade>\d0)s\b"
    r"|\b(?P<whose>girl|boy|child|lad|man|woman|lady|youth|person) of (?:about )?(?P<of>\d{1,2})\b",
    re.IGNORECASE,
)
"""``whose`` is set if the age belongs to a noun that may be somebody else: 'a girl of 15'."""

AGES = (
    # The first match wins, so the more specific come first.
    (r"infant|baby|toddler", 3, 0.7),
    (r"great-grand(?:mother|father)", 86, 0.7),
    (r"grand(?:mother|father|ma|pa|mamma|papa)|granny", 72, 0.7),
    (r"ancient|centenarian|wizened|crone|very old|oldest", 82, 0.7),
    (r"elderly|aged|white-haired|grey-haired|gray-haired", 72, 0.75),
    (r"old (?:man|woman|lady|gentleman|servant|housekeeper|sailor|soldier|nurse|butler|fellow|"
     r"crone|maid|lord|priest|king|queen|farmer|sea|dog)|old and|is old|very aged", 71, 0.7),
    (r"middle-aged|middle aged", 48, 0.8),
    (r"(?:little|small|young) (?:girl|boy|child|sister|brother|son|daughter)s?|children|"
     r"schoolboys?|schoolgirls?", 9, 0.65),
    (r"teenage\w*|adolescent", 15, 0.75),
    (r"youth|lad|lass|page-?boy|apprentice", 17, 0.6),
    (r"young", 23, 0.65),
    (r"child|girls?|boys?|twins", 11, 0.55),
    (r"student|undergraduate|bride|fianc\w+", 22, 0.5),
    (r"retired|widower|veteran|ghost|spectre|phantom|hermit", 64, 0.4),
    (r"housekeeper|butler|judge|bishop|professor|general|admiral|dowager", 58, 0.45),
    (r"rector|vicar|colonel|headmaster|headmistress|widow|matron|minister|landlady|landlord",
     52, 0.4),
    (r"uncle|aunt|doctor|captain|lawyer|inspector|schoolmaster|cook|major", 47, 0.4),
    (r"father|mother|husband|wife|merchant|governess|parson|priest|king|queen", 42, 0.4),
    (r"nurse|sergeant|soldier|sailor|policeman|clerk|coachman|footman", 33, 0.35),
    (r"maid|housemaid|prince|princess|daughter|son|heir|suitor", 22, 0.35),
)  # fmt: skip

AGES_BY_TITLE = (
    (r"master", 11, 0.3),
    (r"miss|mademoiselle", 24, 0.35),
    (r"mrs|madame|mr|monsieur|lord|lady|sir|count|countess|duke|duchess|earl|baron", 45, 0.3),
)

ACCENTS = (
    (r"cockney", "en-GB (Cockney)"),
    (r"scots?|scottish|scotch|scotsman|highlander", "en-GB (Scottish)"),
    (r"irish|irishman|irishwoman", "en-IE"),
    (r"welsh|welshman", "en-GB (Welsh)"),
    (r"yorkshire|lancashire|rustic|rural|country bumpkin|ploughman|gamekeeper", "en-GB (rural)"),
    (r"australian", "en-AU"),
    (r"southern (?:drawl|belle|gentleman)|texan|kentuck\w+|virginian", "en-US (Southern)"),
    (r"american|yankee|new york\w*|bostonian|californian", "en-US"),
    (r"french|frenchman|frenchwoman|parisian|monsieur|mademoiselle", "en-GB (French)"),
    (r"german|prussian|herr|frau", "en-GB (German)"),
    (r"italian|signora?", "en-GB (Italian)"),
    (r"russian", "en-GB (Russian)"),
    (r"indian", "en-IN"),
    (
        r"english|englishman|englishwoman|british|londoner|lord|duke|duchess|earl|viscount|dowager",
        "en-GB",
    ),
)
