"""The sounds of a word in the notations that speech engines take.

``accented`` decides what an accent makes of the sounds: a British voice has no r in 'Marner'.
Everything after that is spelling.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence

from recitara.pronunciation.sounds import SPACE, Phone, Phones, words_of

_YOD_AFTER = ("t", "d", "n", "s", "z", "θ", "l")

_BRITISH = {
    "æ": "a", "oʊ": "əʊ", "ɛə": "eə", "ɪə": "iə", "ɒ̃": "ɒ̃", "æ̃": "æ̃", "r": "ɹ",
}  # fmt: skip
_AMERICAN = {
    "ɒ": "ɑː", "ɛə": "ɛ", "ɪə": "ɪ", "ʊə": "ʊ", "r": "ɹ", "ɒ̃": "ɑ̃", "æ̃": "æ̃",
}  # fmt: skip
_KIRSHENBAUM = {
    "iː": "i:", "ɪ": "I", "i": "i", "ɛ": "E", "æ": "a", "ɑː": "A:", "ɒ": "0", "ɔː": "O:", "ʌ": "V",
    "ʊ": "U", "uː": "u:", "u": "u:", "ɜː": "3:", "ə": "@", "eɪ": "eI", "aɪ": "aI", "ɔɪ": "OI",
    "aʊ": "aU", "oʊ": "oU", "ɛə": "e@", "ɪə": "i@", "ʊə": "U@", "ɒ̃": "O~", "æ̃": "a~", "ŋ": "N",
    "θ": "T", "ð": "D", "ʃ": "S", "ʒ": "Z", "tʃ": "tS", "dʒ": "dZ", "ɡ": "g",
}  # fmt: skip
_XSAMPA = {
    "iː": "i:", "ɪ": "I", "i": "I", "ɛ": "e", "æ": "{", "ɑː": "A:", "ɒ": "Q", "ɔː": "O:", "ʌ": "V",
    "ʊ": "U", "uː": "u:", "u": "u:", "ɜː": "3:", "ə": "@", "eɪ": "eI", "aɪ": "aI", "ɔɪ": "OI",
    "aʊ": "aU", "oʊ": "@U", "ɛə": "e@", "ɪə": "I@", "ʊə": "U@", "ɒ̃": "Q", "æ̃": "{", "ŋ": "N",
    "θ": "T", "ð": "D", "ʃ": "S", "ʒ": "Z", "tʃ": "tS", "dʒ": "dZ", "ɡ": "g", "x": "k",
}  # fmt: skip
_ARPABET = {
    "iː": "iy", "ɪ": "ih", "i": "iy", "ɛ": "eh", "æ": "ae", "ɑː": "aa", "ɒ": "aa", "ɔː": "ao",
    "ʌ": "ah", "ʊ": "uh", "uː": "uw", "u": "uw", "ɜː": "er", "ə": "ax", "eɪ": "ey", "aɪ": "ay",
    "ɔɪ": "oy", "aʊ": "aw", "oʊ": "ow", "ɛə": "eh", "ɪə": "ih", "ʊə": "uh", "ɒ̃": "aa", "æ̃": "ae",
    "ŋ": "ng", "θ": "th", "ð": "dh", "ʃ": "sh", "ʒ": "zh", "tʃ": "ch", "dʒ": "jh", "ɡ": "g",
    "x": "k", "h": "hh", "j": "y",
}  # fmt: skip


def accented(phones: Phones, *, british: bool) -> Phones:
    """Drop what the accent drops: the British r at the end of a syllable, the American j."""
    result: list[Phone] = []
    for word in map(_without_weak_stress, words_of(phones)):
        said: list[Phone] = []
        for index, phone in enumerate(word):
            following = word[index + 1] if index + 1 < len(word) else None
            before = said[-1] if said else None
            ends = following is None or not following.is_vowel
            if british and phone.symbol == "r" and before is not None and before.is_vowel and ends:
                continue
            if (
                not british
                and phone.symbol == "j"
                and before is not None
                and before.symbol in _YOD_AFTER
                and following is not None
                and following.symbol in ("uː", "u")
            ):
                continue
            said.append(phone)
        result += [Phone(SPACE), *said] if result else said
    return tuple(result)


def _without_weak_stress(word: Sequence[Phone]) -> Sequence[Phone]:
    """Leave 'nuh-nuh', the attempts of a stammer, without the stress that a word must have."""
    if any(phone.is_vowel and phone.symbol != "ə" for phone in word) or word[-1].symbol != "ə":
        return word
    return [Phone(phone.symbol) for phone in word]


def espeak_ipa(phones: Phones, *, british: bool) -> str:
    """Write what eSpeak NG prints for a word. Kokoro and Piper learnt to speak from that."""
    symbols = _BRITISH if british else _AMERICAN

    def sign(word: Sequence[Phone], at: int) -> str:
        phone = word[at]
        if not british:
            if (
                phone.symbol == "r"
                and at
                and word[at - 1].symbol == "ə"
                and _ends_syllable(word, at)
            ):
                return ""
            if (
                phone.symbol == "r"
                and at
                and word[at - 1].symbol == "ɜː"
                and _ends_syllable(word, at)
            ):
                return ""
            if phone.symbol == "ə" and word[at + 1 : at + 2] == [Phone("r")]:
                return "ɚ"
            if phone.symbol == "t" and _is_flapped(word, at):
                return "ɾ"
        return symbols.get(phone.symbol, phone.symbol)

    return _written(accented(phones, british=british), sign, {1: "ˈ", 2: "ˌ"})


def espeak_input(phones: Phones, *, british: bool) -> str:
    """Write what eSpeak NG reads between double square brackets."""
    return _written(
        accented(phones, british=british),
        lambda word, at: _KIRSHENBAUM.get(word[at].symbol, word[at].symbol),
        {1: "'", 2: ","},
        space="_|",
    )


def xsampa(phones: Phones, *, british: bool) -> str:
    """Write X-SAMPA as SVOX Pico takes it, with an apostrophe for the main stress."""
    return _written(
        accented(phones, british=british),
        lambda word, at: _XSAMPA.get(word[at].symbol, word[at].symbol),
        {1: "'", 2: "%"},
    )


def arpabet(phones: Phones) -> str:
    """Write the American phone names that Flite takes, with the stress behind the vowel."""
    names = []
    for word in words_of(accented(phones, british=False)):
        for at, phone in enumerate(word):
            if phone.symbol == "r" and at and word[at - 1].symbol == "ɜː":
                continue  # its vowel has the r in it
            stress = str(int(phone.stress == 1)) if phone.is_vowel else ""
            names.append(_ARPABET.get(phone.symbol, phone.symbol) + stress)
    return " ".join(names)


_FROM_ARPABET = {name: sound for sound, name in reversed(_ARPABET.items())} | {
    "er": "ɜːr", "ih": "ɪ", "aa": "ɑː", "ah": "ʌ", "k": "k", "g": "ɡ",
}  # fmt: skip


def from_arpabet(names: Sequence[str]) -> str:
    """Read the phone names that Flite prints. It does not say where the stress is."""
    return "".join(_FROM_ARPABET.get(name, name) for name in names)


def _ends_syllable(word: Sequence[Phone], at: int) -> bool:
    return at + 1 == len(word) or not word[at + 1].is_vowel


def _is_flapped(word: Sequence[Phone], at: int) -> bool:
    """Whether an American says this t like the one in 'water'."""
    if not 0 < at < len(word) - 1 or not word[at + 1].is_vowel or word[at + 1].stress:
        return False
    before = word[at - 1]
    return before.is_vowel or (before.symbol == "r" and at > 1 and word[at - 2].is_vowel)


def _written(
    phones: Phones,
    sign: Callable[[Sequence[Phone], int], str],
    marks: Mapping[int, str],
    space: str = SPACE,
) -> str:
    def word_written(word: Sequence[Phone]) -> Iterable[str]:
        for at, phone in enumerate(word):
            yield marks.get(phone.stress, "") + sign(word, at)

    return space.join("".join(word_written(word)) for word in words_of(phones))
