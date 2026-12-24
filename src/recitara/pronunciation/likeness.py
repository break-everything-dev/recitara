"""How far apart two ways of saying a word are, to an ear that does not mind an accent.

'Hermione' from London has no r and 'Hermione' from Boston has one; both are right. So what
differs between accents costs nothing, what is often blurred costs little, and what makes it
another word costs a full point.
"""

from collections.abc import Sequence
from functools import lru_cache

from recitara.pronunciation.sounds import SPACE, WEAK, Phone, Phones

WRONG_STRESS = 0.5
RIGHT = 0.5
"""Below this distance nobody would call it mispronounced."""

_MISSING_VOWEL = {"ə": 0.4}
_MISSING_CONSONANT = {"h": 0.5, "j": 0.5, "w": 0.6}

_NEAR = {
    frozenset(pair.split("~")): cost
    for cost, pairs in (
        # Accents of English. The three back vowels are one in much of America.
        (0.0, "ɒ~ɑː ɒ~ɔː i~iː i~ɪ u~uː u~ʊ ʌ~ə ɜː~ə ɛ~ɛə"),
        (0.2, "ɑː~ɔː æ~ɑː oʊ~ɔː oʊ~ɒ ɛ~eɪ ɪ~iː ʊ~uː ɪ~ɛ ɒ̃~ɒ æ̃~æ ɒ̃~ɔː ɒ̃~ɑː æ̃~ɛ ɒ̃~æ̃ ɛə~eɪ"),
        (0.5, "ɪ~eɪ ɛ~æ ɛ~ɜː ʌ~ɑː ʌ~ɒ ʌ~ʊ ʌ~æ ʌ~ɜː iː~eɪ aʊ~oʊ ʊ~ɜː uː~oʊ aɪ~ɔɪ ʊ~oʊ"),
        (0.5, "ɔː~aʊ aɪ~eɪ æ~eɪ"),
        (0.4, "p~b t~d k~ɡ f~v s~z ʃ~ʒ tʃ~dʒ θ~ð n~ŋ k~x h~x ʒ~dʒ ʃ~tʃ"),
        (0.6, "θ~t ð~d θ~f ð~v v~w m~n s~ʃ z~ʒ s~θ l~r"),
    )
    for pair in pairs.split()
}  # fmt: skip


def distance(said: Phones, meant: Phones, *, mind_stress: bool = True) -> float:
    """Return roughly how many sounds are wrong in ``said``, where ``meant`` is right."""
    cost = _edits(_leveled(said), _leveled(meant))
    if mind_stress and _main_syllable(said) != _main_syllable(meant):
        cost += WRONG_STRESS
    return cost


def without_stress(phones: Phones) -> Phones:
    """Forget where the stress is, for a reference that does not tell."""
    return tuple(Phone(phone.symbol) for phone in phones)


def error_rate(said: Phones, meant: Phones) -> float:
    """Return the distance as a share of the sounds of the right pronunciation."""
    return distance(said, meant, mind_stress=False) / max(1, len(_leveled(meant)))


def _leveled(phones: Phones) -> tuple[Phone, ...]:
    """Take out what only accents decide: the r before a consonant, and the vowels it made."""
    level: list[Phone] = []
    for index, phone in enumerate(phones):
        following = phones[index + 1] if index + 1 < len(phones) else None
        if phone.symbol == SPACE:
            continue
        if phone.symbol == "r" and (following is None or not following.is_vowel) and level:
            if level[-1].is_vowel:
                continue
        elif phone.symbol in ("ɪə", "ʊə"):
            level += [Phone("i" if phone.symbol == "ɪə" else "u", phone.stress), Phone("ə")]
            if following is not None and following.symbol == "r":
                level.pop()
            continue
        if level and level[-1].symbol == phone.symbol and not phone.is_vowel:
            continue
        level.append(phone)
    return tuple(level)


def _main_syllable(phones: Phones) -> int:
    """Count the syllables after the main stress. From the end, because beginnings get lost."""
    stresses = [phone.stress for phone in _leveled(phones) if phone.is_vowel]
    return len(stresses) - stresses.index(1) if 1 in stresses else 0


def _edits(said: Sequence[Phone], meant: Sequence[Phone]) -> float:
    row = [0.0]
    for phone in meant:
        row.append(row[-1] + _missing(phone))
    for one in said:
        previous, row = row, [row[0] + _missing(one)]
        for index, other in enumerate(meant):
            row.append(
                min(
                    previous[index] + _different(one, other),
                    previous[index + 1] + _missing(one),
                    row[index] + _missing(other),
                )
            )
    return row[-1]


def _missing(phone: Phone) -> float:
    if phone.is_vowel:
        return _MISSING_VOWEL.get(phone.symbol, 0.8)
    return _MISSING_CONSONANT.get(phone.symbol, 1.0)


@lru_cache(maxsize=4096)
def _different(one: Phone, other: Phone) -> float:
    if one.symbol == other.symbol:
        return 0.0
    if one.is_vowel != other.is_vowel:
        return 2.0
    known = _NEAR.get(frozenset((one.symbol, other.symbol)))
    if known is not None:
        return known
    if one.is_vowel:
        unstressed = not one.stress and not other.stress
        weak = one.symbol in WEAK or other.symbol in WEAK
        if unstressed and weak:
            return 0.0 if one.symbol in WEAK and other.symbol in WEAK else 0.4
        return 0.8
    return 1.0
