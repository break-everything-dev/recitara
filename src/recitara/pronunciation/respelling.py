"""Pronunciations written with ordinary letters: 'shi-VAWN', 'hur-MY-uh-nee'.

This is what people see and may type. Every sound has one spelling, so a respelling can be read
back without loss, but for the few sounds that English spelling has no letters for.
"""

import re
from collections.abc import Sequence

from recitara.pronunciation.sounds import SPACE, Phone, Phones, stressed, words_of
from recitara.pronunciation.syllables import Syllable, syllables

_VOWELS = {
    "iː": "ee", "i": "ee", "ɪ": "ih", "ɛ": "eh", "æ": "a", "ɑː": "ah", "ɒ": "o", "ɔː": "aw",
    "ʌ": "uh", "ʊ": "uu", "uː": "oo", "u": "oo", "ɜː": "ur", "ə": "uh", "eɪ": "ay", "aɪ": "y",
    "ɔɪ": "oy", "aʊ": "ow", "oʊ": "oh", "ɛə": "air", "ɪə": "eer", "ʊə": "oor", "ɒ̃": "on",
    "æ̃": "an",
}  # fmt: skip
_CLOSED = {"ɪ": "i", "ɛ": "e", "ʌ": "u"}
"""Vowels that need no h if a consonant follows in the same syllable."""
_WITH_R = {
    "ɑː": "ar", "ɔː": "or", "ɜː": "ur", "ə": "er", "ɛə": "air", "ɪə": "eer", "ʊə": "oor",
    "aɪ": "yr", "aʊ": "owr",
}  # fmt: skip
_CONSONANTS = {
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "ɡ": "g", "m": "m", "n": "n", "ŋ": "ng",
    "f": "f", "v": "v", "θ": "th", "ð": "dh", "s": "s", "z": "z", "ʃ": "sh", "ʒ": "zh", "h": "h",
    "l": "l", "r": "r", "w": "w", "j": "y", "tʃ": "ch", "dʒ": "j", "x": "kh",
}  # fmt: skip


def respelling(phones: Phones) -> str:
    """Write the sounds for people, the stressed syllable in capitals."""
    return SPACE.join(_word(syllables(word, closed=True)) for word in words_of(phones))


def _word(parts: Sequence[Syllable]) -> str:
    written = [syllable_letters(part) for part in parts]
    if len(parts) == 1:
        return written[0]
    return "-".join(
        letters.upper() if part.stress == 1 else letters
        for letters, part in zip(written, parts, strict=True)
    )


def syllable_letters(part: Syllable) -> str:
    """Write one syllable in small letters."""
    at = part.vowel
    if at < 0:
        return "".join(_CONSONANTS[phone.symbol] for phone in part.phones)
    onset = "".join(_CONSONANTS[phone.symbol] for phone in part.phones[:at])
    vowel = part.phones[at].symbol
    coda = [phone.symbol for phone in part.phones[at + 1 :]]
    if coda[:1] == ["r"] and vowel in _WITH_R:
        middle, coda = _WITH_R[vowel], coda[1:]
    elif coda and vowel in _CLOSED:
        middle = _CLOSED[vowel]
    else:
        middle = _VOWELS[vowel]
    if vowel == "aɪ" and not onset:
        middle = "eye" + middle[1:]
    if onset.endswith("g") and not onset.endswith("ng") and middle[0] in "eiy":
        onset += "h"
    tail = "".join(_CONSONANTS[sound] for sound in coda)
    if coda == ["s"]:
        tail = "ss"  # 'cass' is not 'caz'
    return onset + middle + tail


_ONSET = {**{written: sound for sound, written in _CONSONANTS.items()}, "gh": "ɡ", "wh": "w"}
_MIDDLE = {
    "eye": "aɪ", "igh": "aɪ", "yr": "aɪ ə r", "eyer": "aɪ ə r", "owr": "aʊ ə r",
    "air": "ɛə r", "eer": "ɪə r", "oor": "ʊə r", "ar": "ɑː r", "or": "ɔː r", "ur": "ɜː r",
    "er": "ə r", "ee": "iː", "ih": "ɪ", "i": "ɪ", "eh": "ɛ", "e": "ɛ", "a": "æ", "ah": "ɑː",
    "o": "ɒ", "aw": "ɔː", "uh": "ʌ", "u": "ʌ", "uu": "ʊ", "oo": "uː", "ay": "eɪ", "y": "aɪ",
    "oy": "ɔɪ", "ow": "aʊ", "oh": "oʊ", "ə": "ə",
}  # fmt: skip
_CODA = {**_ONSET, "ss": "s", "tch": "tʃ", "ck": "k", "ff": "f", "ll": "l", "nk": "ŋ k", "rr": "r"}


def _choices(table: Sequence[str]) -> str:
    return "|".join(sorted(table, key=len, reverse=True))


_SYLLABLE = re.compile(
    rf"(?P<onset>(?:{_choices([*_ONSET])})*)(?P<middle>{_choices([*_MIDDLE])})"
    rf"(?P<coda>(?:{_choices([*_CODA])})*)"
)


def read_respelling(text: str) -> Phones | None:
    """Read what ``respelling`` writes, or somebody who follows its key. ``None`` if it is not that.

    Only what is divided by hyphens counts, or a single syllable in capitals. 'Shivawn' is
    somebody's own way to write it, and an engine has to make of it what it can.
    """
    phones: list[Phone] = []
    for word in text.split():
        parts = word.split("-")
        if len(parts) == 1 and not (word.isupper() and len(word) > 1):
            return None
        if phones:
            phones.append(Phone(SPACE))
        for part in parts:
            syllable = _read_syllable(part, alone=len(parts) == 1)
            if syllable is None:
                return None
            phones += syllable
    return stressed(phones) if phones else None


def read_syllable(part: str) -> Phones | None:
    """Read one syllable without stress, such as 'nuh'."""
    if part == "the":  # As everybody reads it. By the key it would be the vowel of 'thesis'.
        return (Phone("ð"), Phone("ə"))
    phones = _read_syllable(part, alone=False)
    return tuple(phones) if phones else None


def _read_syllable(part: str, *, alone: bool) -> list[Phone] | None:
    match = _SYLLABLE.fullmatch(part.lower())
    if match is None:
        return None
    stress = 1 if alone or (part.isupper() and len(part) > 1) else 0
    middle = _MIDDLE[match["middle"]].split()
    if not stress and middle == ["ʌ"]:
        middle = ["ə"]
    if not stress and middle == ["iː"] and not match["coda"]:
        middle = ["i"]
    if stress and middle[0] == "ə" and len(middle) > 1:
        middle = ["ɜː", "r"]
    vowel, *rest = middle
    return [
        *(Phone(sound) for sound in _taken_apart(match["onset"], _ONSET)),
        Phone(vowel, stress),
        *(Phone(sound) for sound in rest),
        *(Phone(sound) for sound in _taken_apart(match["coda"], _CODA)),
    ]


def _taken_apart(letters: str, table: dict[str, str]) -> list[str]:
    found = re.findall(_choices([*table]), letters)
    return [sound for written in found for sound in table[written].split()]
