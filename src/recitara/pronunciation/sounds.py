"""The sounds of a word, in one notation that every accent of English can be read from.

The notation is the International Phonetic Alphabet as dictionaries for all English speakers use
it: ``/hərˈmaɪəni/`` keeps its r, and a British voice drops it later. A few foreign sounds that
educated readers do make (the ch of 'loch', the nasal vowels of French) are part of it. What
people, language models and speech engines write is read generously and stored in this one form.
"""

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

VOWELS = (
    "iː", "ɪ", "i", "ɛ", "æ", "ɑː", "ɒ", "ɔː", "ʌ", "ʊ", "uː", "u", "ɜː", "ə",
    "eɪ", "aɪ", "ɔɪ", "aʊ", "oʊ", "ɛə", "ɪə", "ʊə", "ɒ̃", "æ̃",
)  # fmt: skip
CONSONANTS = (
    "p", "b", "t", "d", "k", "ɡ", "m", "n", "ŋ", "f", "v", "θ", "ð", "s", "z", "ʃ", "ʒ", "h",
    "l", "r", "w", "j", "tʃ", "dʒ", "x",
)  # fmt: skip
WEAK = frozenset(("ə", "ɪ", "i", "u"))
"""Vowels that an unstressed syllable may have."""
SPACE = " "
_STRESS = {"ˈ": 1, "ˌ": 2}

_ALIKE = {
    "ɹ": "r", "ɾ": "t", "ɻ": "r", "ʁ": "r", "ʀ": "r", "g": "ɡ", "ɫ": "l", "ʎ": "lj", "ɲ": "nj",
    "ɬ": "l", "ç": "h", "χ": "x", "ħ": "h", "ɦ": "h", "ʍ": "w", "ɣ": "ɡ", "β": "v", "ɸ": "f",
    "c": "k", "q": "k", "ʔ": "", "ʕ": "", "ɕ": "ʃ", "ʑ": "ʒ", "ʂ": "ʃ", "ʐ": "ʒ", "ɖ": "d",
    "ʈ": "t", "ɳ": "n", "ɭ": "l", "ʋ": "v", "ɱ": "m", "ʧ": "tʃ", "ʤ": "dʒ", "ʦ": "ts", "ʣ": "dz",
    "ʨ": "tʃ", "ʥ": "dʒ", "tɕ": "tʃ", "dʑ": "dʒ", "tʂ": "tʃ", "dʐ": "dʒ", "hw": "w",
    "e": "ɛ", "a": "æ", "aː": "ɑː", "ɑ": "ɑː", "ɐ": "ʌ", "ɔ": "ɒ", "o": "oʊ", "oː": "oʊ",
    "eː": "eɪ", "ɛː": "ɛə", "æː": "æ", "əʊ": "oʊ", "ɔʊ": "oʊ", "ɒː": "ɔː", "ɚ": "ər", "ɝ": "ɜːr",
    "ɝː": "ɜːr", "ɜ": "ɜː", "ɨ": "ɪ", "ᵻ": "ɪ", "ɵ": "ə", "ʉ": "uː", "ʉː": "uː", "y": "uː",
    "yː": "uː", "ø": "ɜː", "øː": "ɜː", "œ": "ɜː", "œː": "ɜː", "ɤ": "ʌ", "ɯ": "uː", "ɞ": "ɜː",
    "ɪː": "iː", "əː": "ɜː", "ʌː": "ɑː", "ʊː": "uː", "ai": "aɪ", "ɑɪ": "aɪ", "ɑi": "aɪ",
    "au": "aʊ", "ɑʊ": "aʊ", "æʊ": "aʊ", "oi": "ɔɪ", "ɔi": "ɔɪ", "ɒɪ": "ɔɪ", "oɪ": "ɔɪ",
    "ei": "eɪ", "ɛɪ": "eɪ", "ou": "oʊ", "eə": "ɛə", "iə": "ɪə", "uə": "ʊə", "ᵊ": "ə",
    "ɑ̃": "ɒ̃", "ɑ̃ː": "ɒ̃", "ɔ̃": "ɒ̃", "ɔ̃ː": "ɒ̃", "ɒ̃ː": "ɒ̃", "õ": "ɒ̃", "ɐ̃": "ɒ̃", "ã": "ɒ̃",
    "ɛ̃": "æ̃", "ɛ̃ː": "æ̃", "ẽ": "æ̃", "æ̃ː": "æ̃", "œ̃": "æ̃", "ɜ̃": "æ̃",
}  # fmt: skip
"""Other ways to write a sound, and foreign sounds with what English readers make of them."""

_SEPARATE = ("iə", "uə")
"""Read as one vowel only before an r: in 'Maria' and 'Joshua' they are two syllables."""
_IGNORED = re.compile("[\u0361\u035c\u0329\u032f\u032a\u0325\u030a\u0330\u0324\u02b0\u02b7\u02b2"
                      "\u02e0\u02e4\u207f\u02d1\u203f()\\[\\]/.‧·|‖-]")  # fmt: skip
_KNOWN = {**{s: s for s in (*VOWELS, *CONSONANTS)}, **_ALIKE}
_LONGEST = max(map(len, _KNOWN))
_R_VOWELS = {"ɛ": "ɛə", "ɪ": "ɪə", "ʊ": "ʊə", "iː": "ɪə", "uː": "ʊə", "eɪ": "ɛə", "i": "ɪə"}
"""Vowels before an r that ends its syllable: people write 'bear' with the vowel of 'bed'."""


class UnreadableSoundsError(ValueError):
    """What should be phonetic script contains something else."""


@dataclass(frozen=True, slots=True)
class Phone:
    """One sound. Vowels carry the stress of their syllable: 1 main, 2 lesser, 0 none."""

    symbol: str
    stress: int = 0

    @property
    def is_vowel(self) -> bool:
        """Whether it makes a syllable."""
        return self.symbol in VOWELS


Phones = tuple[Phone, ...]


def parse(ipa: str) -> Phones:
    """Read phonetic script. Several words are divided by spaces.

    Raises ``UnreadableSoundsError`` if a sign has no sound, because then it is not phonetic
    script but, most likely, an ordinary word.
    """
    text = _IGNORED.sub("", unicodedata.normalize("NFD", ipa.strip().strip("/[]")))
    text = unicodedata.normalize("NFC", text).replace(":", "ː").replace("'", "ˈ").replace(",", "ˌ")
    # Composed letters with a tilde come back as letter and tilde, as the tables have them.
    text = re.sub("[ãẽõ]", lambda match: unicodedata.normalize("NFD", match[0]), text)
    phones: list[Phone] = []
    stress = 0
    at = 0
    while at < len(text):
        sign = text[at]
        if sign in _STRESS:
            stress, at = _STRESS[sign], at + 1
        elif sign.isspace():
            at += 1
            if phones and phones[-1].symbol != SPACE:
                phones.append(Phone(SPACE))
        elif sign == "ː":  # a held consonant
            at += 1
        else:
            written = _longest_match(text, at)
            at += len(written)
            for symbol in _split(_KNOWN_NFC[written]):
                is_vowel = symbol in VOWELS
                phones.append(Phone(symbol, stress if is_vowel else 0))
                stress = 0 if is_vowel else stress
    if phones and phones[-1].symbol == SPACE:
        phones.pop()
    if not phones:
        raise UnreadableSoundsError("There is no sound in it.")
    return stressed(_with_r_vowels(phones))


@lru_cache(maxsize=8192)
def is_readable(ipa: str) -> bool:
    """Whether ``parse`` understands it; nothing at all is not readable, either."""
    try:
        parse(ipa)
    except UnreadableSoundsError:
        return False
    return True


def _longest_match(text: str, at: int) -> str:
    for length in range(_LONGEST, 0, -1):
        written = text[at : at + length]
        if len(written) == length and written in _KNOWN_NFC:
            after = text[at + length : at + length + 1]
            if written in _SEPARATE and after not in ("r", "ɹ"):
                continue
            return written
    raise UnreadableSoundsError(f"“{text[at]}” is not a sign for a sound.")


_KNOWN_NFC = {unicodedata.normalize("NFC", written): sound for written, sound in _KNOWN.items()} | {
    unicodedata.normalize("NFD", written): sound for written, sound in _KNOWN.items()
}


def _split(sounds: str) -> list[str]:
    """Take a replacement such as 'ɜːr' apart."""
    if sounds in VOWELS or sounds in CONSONANTS or not sounds:
        return [sounds] if sounds else []
    for length in range(len(sounds) - 1, 0, -1):
        if sounds[:length] in VOWELS or sounds[:length] in CONSONANTS:
            return [sounds[:length], *_split(sounds[length:])]
    raise AssertionError(sounds)


def _with_r_vowels(phones: Sequence[Phone]) -> list[Phone]:
    """Give an r that ends a syllable the vowels that go with it."""
    changed = list(phones)
    for index, phone in enumerate(phones[:-1]):
        following = phones[index + 2] if index + 2 < len(phones) else None
        closes = following is None or not following.is_vowel
        if phones[index + 1].symbol == "r" and closes and phone.symbol in _R_VOWELS:
            changed[index] = Phone(_R_VOWELS[phone.symbol], phone.stress)
        elif phones[index + 1].symbol == "r" and closes and phone.symbol == "ɒ":
            changed[index] = Phone("ɔː", phone.stress)
    return changed


def stressed(phones: Iterable[Phone]) -> Phones:
    """Give every word one main stress, on the first full vowel if nobody said where."""
    result: list[Phone] = []
    for word in words_of(phones):
        vowels = [index for index, phone in enumerate(word) if phone.is_vowel]
        marked = [index for index in vowels if word[index].stress]
        if vowels and not any(word[index].stress == 1 for index in vowels):
            full = [index for index in vowels if word[index].symbol != "ə"]
            main = (marked or full or vowels)[0]
            word[main] = Phone(word[main].symbol, 1)
        result += [Phone(SPACE), *word] if result else word
    return tuple(result)


def words_of(phones: Iterable[Phone]) -> list[list[Phone]]:
    """Divide at the spaces."""
    words: list[list[Phone]] = [[]]
    for phone in phones:
        if phone.symbol == SPACE:
            words.append([])
        else:
            words[-1].append(phone)
    return [word for word in words if word]


def to_ipa(phones: Phones) -> str:
    """Write the sounds the way dictionaries do, with the stress before the syllable."""
    from recitara.pronunciation.syllables import syllables

    marks = {0: "", 1: "ˈ", 2: "ˌ"}
    written = []
    for word in words_of(phones):
        parts = syllables(word)
        written.append(
            "".join(
                (marks[part.stress] if len(parts) > 1 else "")
                + "".join(p.symbol for p in part.phones)
                for part in parts
            )
        )
    return SPACE.join(written)
