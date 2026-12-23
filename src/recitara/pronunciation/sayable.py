"""Makes any row of sounds something that a mouth can say.

'Krk' has no vowel at all, and an engine that finds none spells the word out. People do not:
they slip a neutral vowel in where the consonants pile up. So does this, as rarely as possible.
"""

from collections.abc import Sequence
from itertools import combinations

from recitara.pronunciation.sounds import SPACE, Phone, Phones, stressed, words_of
from recitara.pronunciation.syllables import can_begin, can_end

_NEUTRAL = Phone("ə")
_HISSES = ("s", "z", "ʃ", "ʒ")
_OPENNESS = {
    **dict.fromkeys(("p", "b", "t", "d", "k", "ɡ", "tʃ", "dʒ"), 1),
    **dict.fromkeys(("f", "v", "θ", "ð", "s", "z", "ʃ", "ʒ", "x", "h"), 2),
    **dict.fromkeys(("m", "n"), 3),
    **dict.fromkeys(("l", "r", "w", "j"), 4),
}


def made_sayable(phones: Phones) -> Phones:
    """Return the sounds with neutral vowels where nobody could go without."""
    result: list[Phone] = []
    for word in words_of(phones):
        spoken = _repaired(word)
        result += [Phone(SPACE), *spoken] if result else spoken
    return stressed(result)


def is_sayable(phones: Phones) -> bool:
    """Whether nothing has to be slipped in."""
    return all(len(_repaired(word)) <= len(word) for word in words_of(phones))


def _repaired(word: Sequence[Phone]) -> list[Phone]:
    spoken: list[Phone] = []
    run: list[Phone] = []
    has_vowel = False
    for phone in word:
        if phone.is_vowel:
            spoken += [*_loosened(run, opens=not has_vowel, closes=False), phone]
            run, has_vowel = [], True
        else:
            run.append(phone)
    return spoken + _loosened(run, opens=not has_vowel, closes=True)


def _loosened(run: Sequence[Phone], *, opens: bool, closes: bool) -> list[Phone]:
    """Put as few vowels as possible between consonants that follow each other."""
    if not run:
        return []
    run = [phone for phone, before in zip(run, [None, *run], strict=False) if phone != before]
    fewest = 1 if opens and closes else 0
    for count in range(fewest, len(run) + 2):
        # A vowel before everything is the last resort: 'muh-ksiz' is nearer to 'Mx…' than 'umk-siz'.
        for places in sorted(
            combinations(range(len(run) + 1), count), key=lambda some: some[:1] == (0,)
        ):
            groups = [
                [phone.symbol for phone in run[start:end]]
                for start, end in zip((0, *places), (*places, len(run)), strict=True)
            ]
            if _fit(groups, opens=opens, closes=closes):
                spoken = list(run)
                for place in reversed(places):
                    spoken.insert(place, _NEUTRAL)
                return spoken
    raise AssertionError("a vowel after every consonant is always sayable")


def _fit(groups: Sequence[Sequence[str]], *, opens: bool, closes: bool) -> bool:
    last = len(groups) - 1
    for index, group in enumerate(groups):
        if index == 0 and opens:
            good = _can_open(group)
        elif index == last and closes:
            good = can_end(group)
        else:
            cuts = range(len(group) + 1)
            good = any(can_end(group[:cut]) and _can_open(group[cut:]) for cut in cuts)
        if not good:
            return False
    return True


def _can_open(consonants: Sequence[str]) -> bool:
    """Whether a reader could begin a syllable so, if need be: 'kvas', 'zbig', 'pfennig'."""
    if can_begin(consonants):
        return True
    rest = consonants[1:] if consonants[0] in _HISSES else consonants
    if "ŋ" in rest or len(rest) > 2:
        return False
    levels = [_OPENNESS[sound] for sound in rest]
    return levels == sorted(levels)
