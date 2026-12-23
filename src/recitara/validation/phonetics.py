"""How alike two words sound, judged from their spelling.

A recogniser that has never heard of Canterville writes 'Cantaville' or 'Conterville'. The
voice said it well enough; only the spelling is a guess. So words are reduced to rough
speech sounds and compared with a distance that knows which sounds are easily confused.
"""

import re
from functools import lru_cache

# Ordered: later rules see the result of earlier ones. Capitals are sounds without a letter
# of their own: S as in ship, C as in chip, J as in jam, T as in thin.
_SOUNDS = tuple(
    (re.compile(pattern), sound)
    for pattern, sound in (
        (r"^(?:kn|gn|pn)", "n"),
        (r"^wr", "r"),
        (r"^ps", "s"),
        (r"^who", "hu"),
        (r"eau", "o"),
        (r"^(?:ew|eu)", "yu"),
        (r"ew", "u"),
        (r"ough", "o"),
        (r"igh", "i"),
        (r"gh(?=t|$|n)", ""),
        (r"oul(?=d)", "u"),
        (r"al(?=[km])", "a"),
        (r"mb$", "m"),
        (r"mn$", "m"),
        (r"ph", "f"),
        (r"wh", "w"),
        (r"sch|chr", lambda match: {"sch": "sk", "chr": "kr"}[match[0]]),
        (r"t?ch", "C"),
        (r"ck", "k"),
        (r"[tsc]i(?=[aou])", "S"),
        (r"sh", "S"),
        (r"d?g(?=[eiy])", "J"),
        (r"j", "J"),
        (r"th", "T"),
        (r"[sc]c(?=[eiy])|c(?=[eiy])", "s"),
        (r"qu", "kw"),
        (r"[cq]", "k"),
        (r"x", "ks"),
        (r"(?<=[^aeiou])e$|(?<=[^aeiou])e(?=s$)|(?<=[^aeioudt])e(?=d$)", ""),
        (r"(?<!^)y", "i"),
        (r"([aeiou])[aeiou]+", r"\1"),
        (r"(.)\1+", r"\1"),
    )
)
_VOWELS = "aeiou"
_WEIGHT = {**dict.fromkeys(_VOWELS, 0.3), "h": 0.2, "r": 0.4, "w": 0.5, "y": 0.4}
"""What it costs to miss a sound. Vowels blur, and an English 'r' is often silent."""
_CONFUSED = {
    frozenset(pair): cost
    for cost, pairs in (
        (0.15, ("pb", "td", "kg", "fv", "sz", "CJ", "SC", "gJ")),
        (0.35, ("SJ", "Ss", "Sz", "Tt", "Td", "Tf", "Tv", "Ts", "mn", "kC", "tC", "dJ", "zJ")),
        # The three voiceless stops, and the three voiced, differ by a few milliseconds.
        (0.5, ("pk", "pt", "tk", "bd", "bg", "dg")),
        (0.6, ("lr", "wv", "wr", "wl", "sk", "bv", "pf", "ln")),
    )
    for pair in pairs
}


_LETTER_NAMES = {"b": "bee", "c": "see", "e": "ee", "g": "gee", "k": "kay", "l": "ell"} | {
    "m": "em", "n": "en", "p": "pee", "q": "cue", "r": "are", "s": "ess", "t": "tee",
    "u": "yu", "x": "ex", "y": "why"
}  # fmt: skip
_SAME = {
    word: group[0]
    for group in (
        ("no", "know"), ("one", "won"), ("i", "eye"), ("their", "there", "theyre"),
        ("to", "too", "two"), ("air", "heir"), ("so", "sow", "sew"), ("rain", "reign", "rein"),
        ("cue", "queue"), ("choir", "quire"), ("bow", "beau"), ("tow", "toe"), ("you", "ewe"),
        ("oh", "owe"), ("burrow", "borough"), ("key", "quay"), ("draft", "draught"),
        ("missus", "mistress"),
        # The m is lost in what follows: "whom Mrs. Otis" is said like "who Mrs. Otis".
        ("who", "whom"),
    )
    for word in group
}  # fmt: skip
"""Words that sound the same although the rules above cannot see it."""
_OPPOSITES = ({"he", "she"}, {"his", "her"}, {"him", "them"}, {"can", "cant"})
_ENDINGS = ("s", "es", "d", "ed")
_INFLECTED = 0.8
"""'Eye' for 'eyes' is the commonest slip of all, so it counts as the same word."""


_SCHWA = re.compile(r"(?<=\w\w)(?:[eoau]r|re|a)$")
"""To British ears 'error' and 'era' end alike."""


@lru_cache(maxsize=16384)
def sounds(word: str, *, british: bool = False) -> str:
    """Return the rough sounds of a lower-case word, or of several written together."""
    if british:
        word = _SCHWA.sub("a", word)
    for pattern, sound in _SOUNDS:
        word = pattern.sub(sound, word)
    return word


@lru_cache(maxsize=65536)
def similarity(one: str, other: str) -> float:
    """Return how alike two lower-case words sound, from 0 to 1."""
    if one == other or (one in _SAME and _SAME[one] == _SAME.get(other)):
        return 1.0
    if tells_another_story(one, other):
        return 0.0
    short, long = sorted((one, other), key=len)
    if len(short) > 2 and long.startswith(short) and long[len(short) :] in _ENDINGS:
        return _INFLECTED
    one, other = (_LETTER_NAMES.get(word, word) for word in (one, other))
    return max(
        _likeness(sounds(one, british=british), sounds(other, british=british))
        for british in (False, True)
    )


def _likeness(a: str, b: str) -> float:
    longest = max(_length(a), _length(b))
    return max(0.0, 1.0 - _distance(a, b) / longest) if longest else 0.0


def tells_another_story(one: str, other: str) -> bool:
    """Whether two words are close in sound but mislead whoever hears the wrong one."""
    return {one, other} in _OPPOSITES


def _length(sequence: str) -> float:
    return sum(_WEIGHT.get(sound, 1.0) for sound in sequence)


def _distance(a: str, b: str) -> float:
    row = [0.0]
    for sound in b:
        row.append(row[-1] + _WEIGHT.get(sound, 1.0))
    for first in a:
        previous, row = row, [row[0] + _WEIGHT.get(first, 1.0)]
        for index, second in enumerate(b):
            row.append(
                min(
                    previous[index] + _substitution(first, second),
                    previous[index + 1] + _WEIGHT.get(first, 1.0),
                    row[index] + _WEIGHT.get(second, 1.0),
                )
            )
    return row[-1]


def _substitution(first: str, second: str) -> float:
    if first == second:
        return 0.0
    if first in _VOWELS and second in _VOWELS:
        return 0.15
    return _CONFUSED.get(frozenset((first, second)), 1.2)
