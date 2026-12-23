"""Words with one spelling and two readings: 'read', 'lead', 'wind', 'tear', 'bow'.

Engines choose by the kind of word at best. 'He read the letter' and 'the roof was of lead' go
wrong with all of them. The words next to it often settle the matter, and then it is a rule here.
Where they do not, the place is reported as open, for a language model or a person to decide.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

AT = "@"
"""Stands for the word itself in the patterns."""

_BEFORE_SURE = r"(?:\w+ly |not |never |ever |always |once |already |often |just |all |since |also |even |then )*"
_HAVE = r"\b(?:had|have|has|having|was|were|been|be|being|is|are|'d|'ve|got) " + _BEFORE_SURE
_DO = (
    r"(?:\b(?:to|will|shall|can|could|would|should|must|may|might|did|didn't|don't|do|does|doesn't|"
    r"cannot|can't|couldn't|wouldn't|won't|let me|let us|let him|let her|please|and then|'ll) "
    + _BEFORE_SURE
    + ")"
)
_THE = r"\b(?:the|a|an|this|that|his|her|my|your|their|its|our|one|no|some|any|every|each|another) (?:\w+ ){0,1}"
_DOES_WHAT = r" (?:it|him|her|them|me|us|you|the|a|an|his|my|your|their|its|this|that|these|those|up|round|around|off|down|out|away|open)\b"


@dataclass(frozen=True, slots=True)
class Reading:
    """One of the ways to say a word."""

    ipa: str
    meaning: str
    cues: re.Pattern[str]
    """What stands around the word when this reading is meant."""


def _reading(ipa: str, meaning: str, *cues: str) -> Reading:
    return Reading(ipa, meaning, re.compile("|".join(cues) or r"(?!)"))


_WATER = r"(?:sail|ship|boat|deck|mast|stern|vessel|canoe|anchor|wave|port|starboard)"
_TWO = {
    ("read",): (
        _reading(
            "riːd", "now: to read", f"{_DO}{AT}", r"(?:^|[“\"‘(—] ?)@(?! by| in |,)",
            r"\b(?:able|like|learn(?:ed|t)?|taught|beg\w*|want\w*|try|tried|used|going|how|made|make|"
            r"heard|hear|hearing|helped?) (?:\w+ )?(?:to )?@",
        ),
        _reading(
            "rɛd", "then: has read", f"{_HAVE}{AT}", r"(?<!did )(?<!will )(?<!does )\b(?:he|she|who|it) @",
            r"\b(?:well|widely|deeply|little)[- ]@", r"\b(?:i|we|they|you|and) @.*\b(?:yesterday|ago|last night)\b",
            r"@ (?:aloud|out|as follows)?:", r"\b(?:which|that) @[:,]? ?[“\"‘]",
        ),
    ),
    ("lead",): (
        _reading(
            "lɛd", "the metal", r"\b(?:of|as|like|with|molten|white|red|black|into) (?:molten )?@(?! to| the| a\b)",
            r"@ (?:pipe|roof|pencil|poisoning|weight|coffin|bullet|mine|soldier|sheet|sky|seal|colou?r)",
            r"\b(?:tin|iron|copper|zinc|silver|gold|brass|stone) (?:and|or) @", r"@ (?:and|or) (?:tin|iron|copper|zinc)",
        ),
        _reading(
            "liːd", "to guide", f"{_DO}{AT}", r"@s? (?:the way|to|into|him|her|them|us|me|you|on|in)\b",
            r"\b(?:the|his|her|a|in the|take|took|taking|my|your) @(?:[,.;]| (?:of|in|over|and|at)\b)",
        ),
    ),
    ("wind",): (
        _reading(
            "waɪnd", "to turn", rf"{_DO}{AT}(?:{_DOES_WHAT}|ing)", r"\b(?:to|and) @ (?:up|the clock|his watch|her)",
        ),
        _reading("wɪnd", "moving air", f"{_THE}{AT}", r"\b(?:of|by|against|with|north|south|east|west|and|high) @"),
    ),
    ("winds",): (
        _reading("waɪndz", "turns", r"@ (?:its|up|down|along|through|round|around|away|between|among|off)\b"),
        _reading("wɪndz", "moving air", f"{_THE}{AT}", r"\b(?:of|by|the four|and|high|strong) @"),
    ),
    ("wound",): (
        _reading(
            "waʊnd", "turned", rf"@{_DOES_WHAT}", r"@ (?:about|through|along|in and out|like|between|among|on (?:his|her) )",
            r"\b(?:road|path|river|stream|procession|lane|track|stair\w*|street|valley|stream|brook|trail) @",
        ),
        _reading("wuːnd", "an injury", f"{_THE}{AT}", r"@ (?:in|of|was|had|is|has|that|which|on the)\b", r"\b(?:to|or|not) @"),
    ),
    ("tear",): (
        _reading(
            "tɛər", "to rip", rf"{_DO}{AT}", rf"@{_DOES_WHAT}", r"\b(?:wear and|and) @\b", r"@ (?:in|into) (?:the|his|her|two|pieces)",
        ),
        _reading("tɪər", "from the eye", f"{_THE}{AT}", r"\b(?:single|without a|not a) @", r"@ (?:ran|rolled|fell|stood|dropped|in (?:his|her|my) eye)"),
    ),
    ("tears",): (
        _reading("tɛərz", "rips", r"\b(?:he|she|it|who|which) @", r"@ (?:him|it|them|up|off|away|open)\b"),
        _reading(
            "tɪərz", "from the eyes", r"\b(?:in|into|of|with|to|the|her|his|my|your|their|and|bitter|hot|shed|no|burst\w*|through|from|by|for|salt) @",
            r"@ (?:in|of|ran|rolled|came|streamed|stood|were|fell|from|filled|and)\b",
        ),
    ),
    ("bow",): (
        _reading(
            "baʊ", "to bend; the front of a ship", rf"{_DO}{AT}", r"\b(?:low|deep|polite|slight|stiff|formal|profound|graceful|little|made|with) (?:a )?(?:\w+ )?@",
            rf"{_WATER}.*@", rf"@(?!-window| window).*{_WATER}", r"@ (?:to|before|low|down)\b", r"\bmade (?:him|her|them|me|us) (?:a|his|her) (?:\w+ )?@",
        ),
        _reading(
            "boʊ", "with arrows or ribbons", r"@.*\b(?:arrow|string|ribbon|tie|quiver|violin|fiddle|hair|knot)", r"(?:arrow|string|ribbon|tied|quiver|violin|fiddle|knot).*@",
            r"@[- ](?:and[- ]arrow|window|tie|legs?|on it)",
        ),
    ),
    ("bows",): (
        _reading("baʊz", "bends; the front of a ship", rf"{_WATER}.*@", rf"@.*{_WATER}", r"\b(?:he|she|with|many|made|low|exchanged) (?:\w+ )?@", r"@ (?:to|before|low)\b"),
        _reading("boʊz", "with arrows or ribbons", r"@.*\b(?:arrow|string|ribbon|hair)", r"(?:arrow|string|ribbon|tied).*@"),
    ),
    ("row",): (
        _reading("raʊ", "a quarrel or a noise", r"\b(?:terrible|awful|dreadful|blazing|fearful|jolly|horrid|infernal|frightful|such a|what a|the devil of a|hell of a|kick\w* up a) (?:old )?@", r"@ (?:with|about)\b", r"\bmak\w+ (?:a|such a|that) @"),
        _reading("roʊ", "a line; to move a boat", r"\b(?:front|back|long|first|second|third|last|double|same|next|neat|single|top) @", r"@ of\b", r"\b(?:in a|to|and) @", r"@ (?:upon @|the boat|us|me|him|ashore|back|across|away)"),
    ),
    ("sow",): (
        _reading("saʊ", "a pig", r"\b(?:old|fat|black|white|spotted|the|a) @(?! the| his| wheat| corn)", r"\bpig.*@", r"@.*\b(?:pig|litter|sty|boar)"),
        _reading("soʊ", "to put seeds into the ground", rf"{_DO}{AT}", r"@ (?:the|his|their|your|our|wheat|corn|seeds?|it|them|and reap)\b", r"\b(?:reap|you|they|we) .*@"),
    ),
    ("close",): (
        _reading("kloʊz", "to shut; the end", rf"\b(?:to|will|shall|would|could|did|didn't|must|please|and|not|'ll|can|cannot) @{_DOES_WHAT}", r"\b(?:the|a|its) @ of\b", r"(?:^|[“\"‘] ?)@ (?:the|your|that)\b", r"\bto a @"),
        _reading("kloʊs", "near", r"@ (?:to|by|beside|behind|at|upon|on|together|against|round|under|in|up|enough|friend|attention|air|examination)\b", r"\b(?:so|very|too|as|quite|came|come|drew|draw|sat|stood|keep|kept|was|were|is|hot and) @"),
    ),
    ("minute",): (
        _reading("maɪˈnjuːt", "very small", r"\b(?:most|very|so|too|more) @\b", r"@ (?:detail|particle|description|examination|inspection|particular|portion|quantit|speck|insect|creature|object|account|scrutiny|differen|fragment|and)"),
        _reading("ˈmɪnɪt", "sixty seconds", r"\b(?:a|one|this|that|the|every|last|half a|another|any|each|per|next|first|in a|for a) @"),
    ),
    ("live",): (
        _reading("laɪv", "alive", r"\b(?:a|the|of|real|some|two|three) @(?! in\b| with\b| there| here| to\b| on\b| at\b| for\b|[.,;!?])", r"@ (?:coals?|wire|bait|animals?|broadcast|embers?|cattle|stock|ammunition|shells?)"),
        _reading("lɪv", "to be alive, to dwell", rf"{_DO}{AT}", r"\b(?:i|we|you|they|who|people|and|that|where) @", r"@ (?:in|with|on|at|there|here|to|for|by|alone|together|near|under|among)\b"),
    ),
    ("refuse",): (
        _reading("ˈrɛfjuːs", "rubbish", r"\b(?:of|the|with|and|all|their|any|such) @(?! (?:to|him|her|it|them|me|you|the|a|an|his|my|your)\b)", r"@ (?:heap|of (?:the )?(?:kitchen|city|street|town|house))"),
        _reading("rɪˈfjuːz", "to say no", rf"{_DO}{AT}", r"\b(?:i|we|you|they|who) @", r"@ (?:to|him|her|it|them|me|you|the|a|an|his|my|your)\b"),
    ),
    ("invalid",): (
        _reading("ˈɪnvəliːd", "somebody ill", r"\b(?:the|an|old|poor|confirmed|chronic|her|his|my|dear|helpless|hopeless|little|young) @(?! (?:will|contract|argument|claim|marriage|passport))", r"@ (?:chair|aunt|wife|mother|sister|father|husband|lady)"),
        _reading("ɪnˈvælɪd", "not valid", r"\b(?:is|was|are|were|declared|null and|therefore|legally) @"),
    ),
    ("does",): (
        _reading("doʊz", "female deer", r"\b(?:the|two|three|four|and|of|some|several|young|white) @ (?:and|fled|ran|were|had|grazed|stood|with|lay|leapt|leaped)\b", r"\b(?:stags?|bucks?|fawns?|deer)\b.*@", r"@.*\b(?:stags?|bucks?|fawns?)\b"),
        _reading("dʌz", "a form of 'do'", r"\b(?:he|she|it|that|what|how|who|why|when|where|this|which|and|so|nor|as|than|nobody|one) @", r"@ (?:not|it|he|she|that|this|the|anybody|your|his|her)\b"),
    ),
    ("august",): (
        _reading("ɔːˈɡʌst", "venerable", r"\b(?:an|his|her|your|their|most|so|the) @ (?![0-9])\w"),
    ),
    ("aged",): (
        _reading("ˈeɪdʒɪd", "very old", r"\b(?:the|an|his|her|my|their|poor|those|these|some|two|this|that|your) @(?! (?:in|by|well|[0-9]|about|from))", r"@ (?:man|woman|father|mother|parents?|servant|aunt|priest|king|person|lady|gentleman)"),
        _reading("eɪdʒd", "so many years old", r"@ (?:[0-9]|about|from|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen)\b)", r"\b(?:had|has|have) (?:\w+ )?@"),
    ),
    ("learned",): (
        _reading("ˈlɜːrnɪd", "knowing much", r"\b(?:a|the|most|very|his|her|my|your|this|these|those|some|many|so|more|and|of) @ (?!(?:to|that|the|from|it|how|by|in|at|a|my|his|her|of|something|nothing)\b)", r"@ (?:man|men|judge|friend|gentle\w+|doctor|professor|society|counsel|works?|books?)"),
        _reading("lɜːrnd", "past of 'learn'", rf"{_HAVE}{AT}", r"\b(?:i|he|she|we|they|you|who|never|soon|and) @", r"@ (?:to|that|the|from|it|how|by|a)\b"),
    ),
    ("polish",): (
        _reading("ˈpoʊlɪʃ", "from Poland", r"(?!)"),
        _reading("ˈpɒlɪʃ", "to make shiny", rf"{_DO}{AT}", r"@ (?:the|his|her|my|your|it|up|off|them)\b", r"\b(?:french|boot|shoe|high|floor|a|of|nail|with) @"),
    ),
    ("moped",): (_reading("moʊpt", "was sad", r"\b(?:he|she|they|i|we|who|and|had|have) (?:\w+ )?@", r"@ (?:about|around|in|and)\b"),),
    ("slough",): (
        _reading("slʌf", "to shed", rf"{_DO}{AT} off", r"@(?:ed|ing)? off\b"),
        _reading("slaʊ", "a swamp", f"{_THE}{AT}", r"@ of\b"),
    ),
}  # fmt: skip
_READINGS = {word: readings for words, readings in _TWO.items() for word in words}
_OFTEN_OPEN = frozenset("read lead wound tear tears bow bows row sow close live refuse".split())  # noqa: SIM905
"""Where the rules leave these open, it is worth asking. The others have one common reading, which
every engine takes, and a rare one, which the rules look for."""
_NEARBY = 60
_SENTENCE_BREAK = re.compile(r"[.!?…]['”’\")]*\s|\n\s*\n")
_WORDS = re.compile(rf"(?<![\w'’-])(?:{'|'.join(_READINGS)})(?![\w'’])", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One place where such a word stands."""

    word: str
    start: int
    end: int
    readings: tuple[Reading, ...]
    chosen: Reading | None
    """What the words around it say, or ``None`` if they say nothing or contradict each other."""

    @property
    def is_open(self) -> bool:
        """Whether somebody who understands the sentence should decide."""
        return self.chosen is None and self.word.lower() in _OFTEN_OPEN


def occurrences(text: str) -> Iterator[Occurrence]:
    """Find every word with two readings and decide what can be decided."""
    for match in _WORDS.finditer(text):
        readings = _READINGS[match[0].lower()]
        yield Occurrence(
            match[0], match.start(), match.end(), readings, _chosen(text, match, readings)
        )


def _chosen(
    text: str, match: re.Match[str], readings: tuple[Reading, ...]
) -> Reading | None:
    word = match[0]
    if word == "August":
        return None
    before = _SENTENCE_BREAK.split(text[max(0, match.start() - _NEARBY) : match.start()])[-1]
    after = _SENTENCE_BREAK.split(text[match.end() : match.end() + _NEARBY])[0]
    if word == "Polish" and before.strip(" “\"‘("):
        return readings[0]
    around = re.sub(r"\s+", " ", f"{before}{AT}{after}".replace("’", "'")).lower()
    fitting = [reading for reading in readings if reading.cues.search(around)]
    if len(fitting) > 1:
        close = around[max(0, around.index(AT) - 16) : around.index(AT) + 12]
        fitting = [reading for reading in fitting if reading.cues.search(close)] or fitting
    return fitting[0] if len(fitting) == 1 else None
