"""Recognises the same person in two casts."""

import re
from collections.abc import Callable, Sequence

from recitara.domain.cast import Cast, Character
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender

_MALE = frozenset(("mr", "mister", "sir", "lord", "monsieur", "father", "uncle", "master", "king"))
_FEMALE = frozenset(
    ("mrs", "miss", "ms", "lady", "madame", "madam", "mademoiselle", "mother", "aunt", "queen")
)
_RANKS_WORDS = (
    "dr doctor professor prof captain capt colonel col general gen major lieutenant sergeant "
    "inspector judge rev reverend st saint count baron duke the of de old young little"
)
_RANKS = frozenset(_RANKS_WORDS.split())
_Test = Callable[[Character, Character], bool]


class Matches:
    """Pairs of the same person, and those who could be one of several."""

    def __init__(self, current: Cast, imported: Cast) -> None:
        self.found: dict[str, Character] = {}
        """Id in the current cast to the entry in the imported one."""
        self.doubtful: dict[str, tuple[str, ...]] = {}
        """Id in the current cast to the names it might refer to."""
        for test in (_same_id, _same_name, _compatible_name):
            self._pair(current, imported, test)

    def _pair(self, current: Cast, imported: Cast, test: _Test) -> None:
        """Accept a pair only if neither side has another partner to choose from."""
        used = {character.id for character in self.found.values()}
        here = [c for c in current.characters if c.id not in self.found]
        there = [c for c in imported.characters if c.id not in used]
        for character in here:
            partners = [other for other in there if test(character, other)]
            if not partners:
                continue
            rivals = [c for c in here if test(c, partners[0])]
            if len(partners) == 1 and len(rivals) == 1:
                self.found[character.id] = partners[0]
                self.doubtful.pop(character.id, None)
            else:
                self.doubtful[character.id] = tuple(partner.name for partner in partners)


def _same_id(one: Character, other: Character) -> bool:
    return one.id == other.id and not _different_people(one, other)


def _same_name(one: Character, other: Character) -> bool:
    shared = _names(one) & _names(other)
    return bool(shared) and not _different_people(one, other)


def _compatible_name(one: Character, other: Character) -> bool:
    """'Mrs. Otis' may be 'Lucretia Otis', but 'Virginia Otis' is not."""
    if _different_people(one, other):
        return False
    return any(a <= b or b <= a for a in _cores(one) for b in _cores(other))


def _names(character: Character) -> set[str]:
    return {" ".join(_words(name)) for name in (character.name, *character.aliases)}


def _cores(character: Character) -> list[frozenset[str]]:
    """Return each name without its titles: 'Mrs. Otis' is just 'otis'."""
    titles = _MALE | _FEMALE | _RANKS
    cores = (frozenset(_words(name)) - titles for name in (character.name, *character.aliases))
    return [core for core in cores if core]


def _words(name: str) -> Sequence[str]:
    return re.findall(r"[^\W_]+", name.casefold().replace("'s", "").replace("’s", ""))


def _different_people(one: Character, other: Character) -> bool:
    """Whether the two cannot be the same, because one is a man and the other a woman."""
    genders = {_gender(one), _gender(other)}
    return genders == {Gender.MALE, Gender.FEMALE}


def _gender(character: Character) -> Gender:
    words = {word for name in (character.name, *character.aliases) for word in _words(name)}
    if bool(words & _MALE) != bool(words & _FEMALE):
        return Gender.MALE if words & _MALE else Gender.FEMALE
    gender = character.design.gender
    return Gender.NEUTRAL if gender.basis is Basis.DEFAULT else gender.value
