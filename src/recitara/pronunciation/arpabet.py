"""From the notation of the American dictionary to one that all accents can be read from.

The dictionary writes 'sorry' and 'palm' with one vowel, as Americans say them. The letters tell
which one a British reader would use, so they are looked at as well.
"""

from collections.abc import Sequence

from recitara.pronunciation.sounds import Phone, Phones, stressed

Unit = tuple[str, tuple[str, ...]]
"""A few letters and the sounds they stand for: ``("ph", ("F",))``."""

_SOUNDS = {
    "AA": "ɑː", "AE": "æ", "AH": "ʌ", "AO": "ɔː", "AW": "aʊ", "AY": "aɪ", "B": "b", "CH": "tʃ",
    "D": "d", "DH": "ð", "EH": "ɛ", "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ",
    "IY": "iː", "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ", "OW": "oʊ",
    "OY": "ɔɪ", "P": "p", "R": "r", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "UH": "ʊ",
    "UW": "uː", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}  # fmt: skip
_LETTER_VOWELS = "aeiouy"


def from_units(units: Sequence[Unit]) -> Phones:
    """Translate one dictionary entry, letter by letter."""
    flat = [(letters, sign) for letters, signs in units for sign in signs]
    phones: list[Phone] = []
    for index, (letters, sign) in enumerate(flat):
        base, stress = _taken_apart(sign)
        next_letters, following = flat[index + 1] if index + 1 < len(flat) else ("", "")
        after = flat[index + 2][1] if index + 2 < len(flat) else ""
        if base == "HH" and following == "W":
            continue  # 'Whitby': the h of 'wh' is Scottish and Southern
        if base == "ER":
            phones += [Phone("ɜː" if stress else "ə", stress), Phone("r")]
            continue
        if base == "UW" and letters[0] in "ue" and phones and phones[-1].symbol in ("t", "d", "n"):
            phones.append(Phone("j"))
        before_r = following == "R"
        open_r = before_r and after[-1:].isdigit()
        phones.append(Phone(_vowel(base, stress, letters, next_letters, before_r, open_r), stress))
    return stressed(phones)


def _taken_apart(sign: str) -> tuple[str, int]:
    return (sign[:-1], int(sign[-1])) if sign[-1].isdigit() else (sign, 0)


def _vowel(  # noqa: PLR0913 - what a vowel depends on
    base: str, stress: int, letters: str, next_letters: str, before_r: bool, open_r: bool
) -> str:
    plain = _SOUNDS[base]
    if base == "AH" and not stress:
        return "ə"
    if base == "IY" and before_r and not open_r:
        return "ɪə"
    if base == "IY" and not stress:
        return "i"
    if letters[0] == "o" and (base == "AA" or (base == "AO" and not before_r)):
        return "ɒ" if letters == "o" else plain
    if not before_r:
        return plain
    if base == "EH":
        if open_r and letters == "a" and next_letters == "rr":
            return "æ"
        return "ɛ" if open_r and letters == "e" else "ɛə"
    if base == "IH":
        return "ɪ" if open_r and letters in ("i", "y") else "ɪə"
    return "ʊə" if base == "UH" else plain
