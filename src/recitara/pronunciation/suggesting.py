"""How to say a word when there is nobody to ask: noises, letters, origins, and at last a guess.

Whatever comes in, something comes out that a voice can say. Only what is meant to be named
letter by letter ever is.
"""

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from recitara.pronunciation.dictionary import english
from recitara.pronunciation.exclamations import drawn_out, noise
from recitara.pronunciation.guessing import guess
from recitara.pronunciation.initials import are_initials
from recitara.pronunciation.origins import read_by_origin
from recitara.pronunciation.sayable import made_sayable
from recitara.pronunciation.sounds import Phone, Phones, parse, stressed

_AS_ENGLISH_WRITES = str.maketrans(
    {
        "ł": "l", "ß": "ss", "ø": "o", "æ": "ae", "œ": "oe", "đ": "d", "ð": "th", "þ": "th",
        "ı": "i", "ñ": "ny", "ç": "s", "š": "sh", "ś": "sh", "ş": "sh", "ș": "sh", "č": "ch",
        "ć": "ch", "ž": "zh", "ź": "zh", "ż": "zh", "ř": "rj", "ń": "ny", "ğ": "", "ț": "ts",
        "ţ": "ts", "å": "o", "ő": "o", "ű": "u", "ŋ": "ng", "ə": "a",
    }
)  # fmt: skip
_CLASS = ((0.8, 0.7), (0.5, 0.55), (0.25, 0.4), (0.0, 0.3))
"""How often a guess is right, by its share of all readings. Measured on 2,500 real names that the
dictionary does not have; see ``docs/pronunciation.md``."""


@dataclass(frozen=True, slots=True)
class Suggestion:
    """A way to say a word, and why we think so."""

    phones: Phones
    """Empty if the word is best read letter by letter, which every engine does by itself."""
    reason: str
    confidence: float
    origin: str = ""


@lru_cache(maxsize=16384)
def suggest(word: str) -> Suggestion:
    """Say how ``word`` probably sounds. Every word gets an answer."""
    if (sound := noise(word)) is not None:
        return Suggestion(sound, "A noise, written the way it sounds.", 0.7)
    if are_initials(word):
        return Suggestion((), "Capitals that make no word, so the letters are named.", 0.7)
    if (plain := drawn_out(word)) and (known := _dictionary(plain)):
        return Suggestion(known, f"“{plain}”, drawn out.", 0.8)
    lowered = unicodedata.normalize("NFC", word).lower()
    letters = plain_letters(word)
    if known := _dictionary(letters):
        sure = 0.95 if english().is_corrected(letters) else 0.8
        return Suggestion(known, "From a pronunciation dictionary.", sure)
    if origins := read_by_origin(lowered):
        name, phones = origins[0]
        return Suggestion(made_sayable(phones), f"Read as {name}, from its spelling.", 0.5, name)
    return _guessed(word)


def _dictionary(word: str) -> Phones | None:
    if not re.search("[aeiouy]", word):
        return None  # It knows 'ccs' and 'tv', and how their letters are named.
    readings = english().readings(word)
    return readings[0] if readings else None


def _guessed(word: str) -> Suggestion:
    if re.search(r"(?i)q['’ʼ](?!s?$)", word):  # As in Q'eqchi': a kind of k, not "kyoo".
        word = re.sub("(?i)q['’ʼ]?", "k", word)
    parts = [part for part in re.split(r"['’ʼ-]", word) if plain_letters(part)] or [word]
    phones: list[Phone] = []
    share = 1.0
    for part in parts:
        best = _readable(plain_letters(part))
        phones += best[0]
        share *= best[1]
    confidence = next(sure for limit, sure in _CLASS if share >= limit)
    return Suggestion(
        made_sayable(_with_one_stress(tuple(phones))),
        "A guess from its spelling, by comparison with words that a dictionary knows.",
        confidence,
    )


_CONSONANTS = {
    "sch": "ʃ", "ch": "tʃ", "sh": "ʃ", "th": "θ", "ph": "f", "kh": "k", "gh": "ɡ", "zh": "ʒ",
    "ck": "k", "ng": "ŋ", "wh": "w", "c": "k", "q": "k", "x": "ks", "g": "ɡ", "j": "dʒ",
}  # fmt: skip


def consonants_of(letters: str) -> list[str]:
    """Return the sound of the consonants with which ``letters`` begin, in phonetic script."""
    table = "|".join((*_CONSONANTS, "[^aeiouy]"))
    beginning = re.match(rf"(?:{table})*", letters)
    return (
        [_CONSONANTS.get(some, some) for some in re.findall(table, beginning[0])]
        if beginning
        else []
    )


def _letter_by_sound(letters: str) -> Phones:
    """Give every consonant its usual sound.

    For words without a vowel. The dictionary teaches to name such letters: it has 'mr' and 'tv'.
    """
    table = "|".join((*_CONSONANTS, "."))
    sounds = [_CONSONANTS.get(some, some) for some in re.findall(table, letters)]
    return parse("".join(sounds))


def _readable(letters: str) -> tuple[Phones, float]:
    if letters and not re.search("[aeiouy]", letters):
        return _letter_by_sound(letters), 0.0
    guesses = guess(letters) if letters else ()
    if not guesses:
        return (Phone("ə", 1),), 0.0
    return guesses[0].phones, guesses[0].share


def _with_one_stress(phones: Phones) -> Phones:
    """Keep the last of several main stresses, as in foreign names, and weaken the others."""
    mains = [index for index, phone in enumerate(phones) if phone.stress == 1]
    return stressed(
        Phone(phone.symbol, 2) if index in mains[:-1] else phone
        for index, phone in enumerate(phones)
    )


def plain_letters(word: str) -> str:
    """Write a word with the letters a to z, foreign ones as an English reader would take them."""
    lowered = unicodedata.normalize("NFC", word).lower()
    lowered = re.sub("é(e?s?)$", r"ay", lowered).translate(_AS_ENGLISH_WRITES)
    decomposed = unicodedata.normalize("NFD", lowered)
    return "".join(letter for letter in decomposed if "a" <= letter <= "z")
