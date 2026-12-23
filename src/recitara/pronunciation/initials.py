"""Letters that are meant as letters, 'FBI', and those that are read as a word, 'NATO'."""

from recitara.pronunciation.sounds import Phones, parse, stressed

_NAMES = {
    "a": "eɪ", "b": "biː", "c": "siː", "d": "diː", "e": "iː", "f": "ɛf", "g": "dʒiː",
    "h": "eɪtʃ", "i": "aɪ", "j": "dʒeɪ", "k": "keɪ", "l": "ɛl", "m": "ɛm", "n": "ɛn", "o": "oʊ",
    "p": "piː", "q": "kjuː", "r": "ɑːr", "s": "ɛs", "t": "tiː", "u": "juː", "v": "viː",
    "w": "ˈdʌbəljuː", "x": "ɛks", "y": "waɪ", "z": "zɛd",
}  # fmt: skip
_LONGEST = 5
"""Nobody spells out more letters than that."""
_VOWELS = frozenset("AEIOU")


def are_initials(word: str) -> bool:
    """Whether the capitals of ``word`` are to be named one by one.

    Only capitals can be initials, and only if they are few and do not make a word that could be
    said: 'FBI' and 'RSPCA', but not 'NATO' or 'BAFTA'.
    """
    if not word.isalpha() or not word.isascii() or not word.isupper():
        return False
    if not 2 <= len(word) <= _LONGEST:
        return False
    return not _could_be_a_word(word)


def _could_be_a_word(word: str) -> bool:
    """Whether at least four letters take turns between vowels and consonants: 'NATO', 'AWOL'."""
    shape = "".join("v" if letter in _VOWELS else "c" for letter in word)
    if len(word) < 4 or "vv" in shape or "ccc" in shape:
        return False
    ends_well = not shape.endswith("cc") or len(word) > 4
    return shape.startswith(("cvc", "vcv", "ccv")) and ends_well


def spelt_out(word: str) -> Phones:
    """Return the names of the letters, the last one stressed as people do."""
    names = [parse(_NAMES[letter]) for letter in word.lower()]
    phones = [phone for name in names for phone in name]
    last = len(phones) - len(names[-1])
    return stressed(
        type(phone)(phone.symbol, phone.stress if index >= last else 2 * bool(phone.stress))
        for index, phone in enumerate(phones)
    )
