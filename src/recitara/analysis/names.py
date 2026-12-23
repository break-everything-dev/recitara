"""Names of people: which belong together, which cannot, and what they tell about gender."""

import re
import unicodedata
from collections.abc import Container, Iterable
from dataclasses import dataclass

from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID
from recitara.domain.voice import Gender

_FEMALE_TITLES = {
    *("mrs", "miss", "ms", "lady", "madame", "madam", "mademoiselle", "mme", "mlle", "dame"),
    *("duchess", "countess", "baroness", "marchioness", "queen", "princess", "empress"),
    *("aunt", "sister", "mother", "grandmother", "señora", "señorita", "signora", "frau"),
}
_MALE_TITLES = {
    *("mr", "sir", "lord", "master", "monsieur", "m", "duke", "count", "earl", "baron"),
    *("marquis", "king", "prince", "emperor", "uncle", "brother", "father", "grandfather"),
    *("señor", "don", "signor", "herr", "squire", "friar", "abbé"),
}
_NEUTRAL_TITLES = {
    *("dr", "doctor", "prof", "professor", "captain", "capt", "colonel", "col", "major"),
    *("general", "sergeant", "lieutenant", "inspector", "judge", "rev", "reverend", "saint", "st"),
}
_FEMALE_NOUNS = _FEMALE_TITLES | {
    *("woman", "girl", "wife", "widow", "maid", "daughter", "niece", "granddaughter", "mamma"),
    *("mama", "mum", "heroine", "hostess", "witch", "actress", "governess", "nun", "housemaid"),
    *("she", "her", "housekeeper", "nurse", "bride", "landlady", "gentlewoman", "lass"),
}
_MALE_NOUNS = _MALE_TITLES | {
    *("man", "boy", "gentleman", "husband", "son", "nephew", "grandson", "papa", "dad", "he"),
    *("fellow", "hero", "host", "wizard", "monk", "priest", "vicar", "butler", "footman", "groom"),
    *("policeman", "sailor", "soldier", "coachman", "peer", "landlord", "bridegroom", "lad"),
    *("chap", "youth", "minister", "clergyman", "rector", "his", "schoolboy"),
}
_GENERIC_NOUNS = {
    *("man", "woman", "boy", "girl", "gentleman", "lady", "child", "fellow", "lad", "lass"),
    *("youth", "person", "creature", "chap", "husband", "wife", "father", "mother", "son"),
    *("daughter", "brother", "sister", "friend", "companion", "visitor", "stranger", "guest"),
    *("other", "one", "speaker", "voice", "latter", "former"),
}
_NOBODY_NOUNS = {"other", "one", "person", "creature", "voice", "speaker", "latter", "former"}
"""Generic nouns that only point at somebody and never introduce anybody."""
_OCCUPATIONS = {
    *("clerk", "servant", "cook", "valet", "gardener", "secretary", "assistant", "partner"),
    *("cousin", "neighbour", "neighbor", "colleague", "guardian", "tutor", "governor", "agent"),
    *("mistress", "grandchild", "twin", "apprentice", "pupil", "teacher", "lawyer", "driver"),
}
PERSON_NOUNS = {
    noun
    for noun in _FEMALE_NOUNS | _MALE_NOUNS | _NEUTRAL_TITLES | _GENERIC_NOUNS | _OCCUPATIONS
    if len(noun) > 2 and noun not in _NOBODY_NOUNS | {"her", "his", "she", "count", "saint"}
}
"""Nouns that are people whatever stands in front of them."""
SPOUSE_TITLE = {
    **dict.fromkeys(["wife", "lady", "mother", "mamma", "mama"], "Mrs."),
    **dict.fromkeys(["husband", "father", "papa"], "Mr."),
}
"""What the other half of a couple is called when the first half has a surname."""
_SAME_TITLE = {"doctor": "dr", "professor": "prof", "reverend": "rev", "capt": "captain"}
_LINKS = {"de", "of", "von", "van", "du", "la", "le", "der", "den", "di", "da", "the", "and", "y"}
_ARTICLES = {"the", "a", "an", "his", "her", "their", "my", "our", "your", "that", "this"}
_SHORT_FORMS = {
    **dict.fromkeys(["tom", "tommy"], "thomas"),
    **dict.fromkeys(["bill", "billy", "will", "willie"], "william"),
    **dict.fromkeys(["bob", "bobby", "rob", "robin"], "robert"),
    **dict.fromkeys(["dick", "rick"], "richard"),
    **dict.fromkeys(["ned", "ted", "teddy"], "edward"),
    **dict.fromkeys(["jack", "johnny"], "john"),
    **dict.fromkeys(["harry", "hal"], "henry"),
    **dict.fromkeys(["jim", "jimmy", "jem", "jamie"], "james"),
    **dict.fromkeys(["charley", "charlie"], "charles"),
    **dict.fromkeys(["lizzy", "lizzie", "eliza", "beth", "betsy", "bess", "betty"], "elizabeth"),
    **dict.fromkeys(["kate", "kitty", "katie", "cathy"], "catherine"),
    **dict.fromkeys(["meg", "maggie", "peggy", "daisy"], "margaret"),
    **dict.fromkeys(["molly", "polly"], "mary"),
    **dict.fromkeys(["nell", "nelly", "nellie"], "ellen"),
    **dict.fromkeys(["fanny", "frank"], "francis"),
    **dict.fromkeys(["sally", "sadie"], "sarah"),
}
_WORD = re.compile(r"[^\W\d_][\w'’-]*")
_OWNED = re.compile(
    r"(?P<owner>(?:.*\s)?[^\W\d_a-z][\w'’-]*?)(?:['’]s|(?<=s)['’])\s+(?P<what>[^\W\d_A-Z][\w'’ -]*)"
)
_INITIAL = re.compile(r"[A-Z]\.?")


@dataclass(frozen=True, slots=True)
class PersonName:
    """A name taken apart: ``Miss Virginia E. Otis`` is ``miss`` + ``virginia otis``."""

    title: str
    words: tuple[str, ...]
    is_proper: bool
    """False for descriptions such as "the old housekeeper"."""
    owner: str = ""
    """As written, whose nephew "Scrooge's nephew" is: "Scrooge"."""

    @property
    def noun(self) -> str:
        """The head of a description: "housekeeper"."""
        return self.words[-1] if self.words else self.title


def parse_name(name: str) -> PersonName:
    """Take a name or a description apart. Initials, articles and case are dropped."""
    words = [w for w in _WORD.findall(name) if not (len(w) == 1 and _INITIAL.fullmatch(w))]
    lowered = [_fold(w).removesuffix("'s") for w in words]
    titles = _FEMALE_TITLES | _MALE_TITLES | _NEUTRAL_TITLES
    has_article = bool(lowered) and lowered[0] in _ARTICLES
    is_rank = len(lowered) > 1 and lowered[0] in titles and lowered[1] == "of"
    has_capital = any(w[:1].isupper() for w in words)
    if owned := _OWNED.fullmatch(name.strip()):
        # Not a name, although it has a capital: "Scrooge's nephew" is not Scrooge.
        what = tuple(_fold(w) for w in _WORD.findall(owned["what"]))
        return PersonName("", what, is_proper=False, owner=owned["owner"])
    if has_article or is_rank or not has_capital:
        # "the Duke of Cheshire" and "the little Duke" share what matters: "duke".
        described = [w for w in lowered if w not in _ARTICLES]
        if "of" in described[1:]:
            described = described[: described.index("of", 1)]
        return PersonName("", tuple(w for w in described if w not in _LINKS), is_proper=False)
    title = ""
    while len(lowered) > 1 and lowered[0] in titles:
        title = title or lowered[0]
        words, lowered = words[1:], lowered[1:]
    # Lower case in front of a name is an epithet: "little Virginia".
    named = [
        low
        for low, word in zip(lowered, words, strict=True)
        if word[:1].isupper() and low not in _LINKS
    ]
    return PersonName(_SAME_TITLE.get(title, title), tuple(named), is_proper=True)


def gender_of_name(name: str) -> Gender | None:
    """What a title or a noun such as "girl" says about gender. ``None`` if nothing."""
    words = [_fold(w) for w in _WORD.findall(name)]
    parsed = parse_name(name)
    if parsed.title in _FEMALE_TITLES:
        return Gender.FEMALE
    if parsed.title in _MALE_TITLES:
        return Gender.MALE
    for word in reversed(words):
        if word in _FEMALE_NOUNS:
            return Gender.FEMALE
        if word in _MALE_NOUNS:
            return Gender.MALE
    return None


def is_generic(name: str) -> bool:
    """Whether a description points at somebody known from context, as "the girl" does.

    "Alice's sister" does not: there is no need to know who was talked about.
    """
    parsed = parse_name(name)
    return not parsed.is_proper and not parsed.owner and parsed.noun in _GENERIC_NOUNS


def introduces_somebody(name: str, *, speaks: bool) -> bool:
    """Whether a description may enter somebody new, such as "a porter".

    Beside a speech verb (``speaks``) nearly any noun is a person, even "the kettle". Elsewhere
    the noun must say so by itself, or "A new idea came to her" would enter an idea.
    """
    parsed = parse_name(name)
    if parsed.is_proper or not parsed.noun or parsed.noun in _NOBODY_NOUNS:
        return False
    is_capitalised = any(w[:1].isupper() and _fold(w) == parsed.noun for w in _WORD.findall(name))
    known = _FEMALE_NOUNS | _MALE_NOUNS | _NEUTRAL_TITLES | _GENERIC_NOUNS
    is_person = parsed.noun in known or parsed.noun.endswith(("man", "woman", "maid", "men"))
    return speaks or is_capitalised or is_person


def is_plural(name: str) -> bool:
    """Whether a description names several people: "the twins", "the servants"."""
    parsed = parse_name(name)
    noun = parsed.noun
    if parsed.is_proper and not name.lower().startswith("the "):
        return False
    irregular = {"people", "crowd", "children", "men", "women", "gentlemen", "police", "family"}
    return noun in irregular or (noun.endswith("s") and not noun.endswith(("ss", "us", "is")))


def same_name(one: str, other: str) -> bool:
    """Whether two names can be read as the same person without knowing the story.

    "Mr. Otis" and "Mr. Hiram B. Otis" yes, "Mr. Otis" and "Mrs. Otis" no, "Miss Otis" and
    "Virginia" no, because nothing in the names says so.
    """
    a, b = parse_name(one), parse_name(other)
    if not a.words or not b.words or a.is_proper != b.is_proper:
        return False
    if _titles_clash(a.title, b.title):
        return False
    if not a.is_proper:
        others = a.owner and b.owner and not same_name(a.owner, b.owner) and a.owner != b.owner
        return a.noun == b.noun and not others and not is_generic(one)
    if a.words == b.words:
        return True
    short, long = sorted((a, b), key=lambda n: len(n.words))
    if short.words[0] == long.words[0]:
        return set(short.words) <= set(long.words)
    # A bare surname fits a full name only if the title agrees: "Mr. Otis" is Hiram, not
    # Washington.
    return short.words == long.words[-len(short.words) :] and bool(
        short.title and short.title == long.title
    )


def with_surname_of(title: str, name: str) -> str:
    """The spouse's name: ``with_surname_of("Mrs.", "Mr. Bennet")`` is "Mrs. Bennet".

    Empty if ``name`` is not a proper name.
    """
    parsed = parse_name(name)
    return f"{title} {parsed.words[-1].capitalize()}" if parsed.is_proper and parsed.words else ""


def clearly_different(one: str, other: str) -> bool:
    """Whether two names cannot be one person: another title, or another first name."""
    a, b = parse_name(one), parse_name(other)
    if _titles_clash(a.title, b.title):
        return True
    both_full = a.is_proper and b.is_proper and len(a.words) > 1 and len(b.words) > 1
    return (
        both_full and a.words[-1] == b.words[-1] and not _may_be_short_for(a.words[0], b.words[0])
    )


def slug(name: str, taken: Container[str] = ()) -> str:
    """A readable id such as ``mrs-umney``, different from all ``taken`` ones."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower().replace("'", "")).strip("-")[:48]
    base = base or "speaker"
    candidate, number = base, 2
    while candidate in taken or candidate in (NARRATOR_ID, UNKNOWN_ID):
        candidate = f"{base}-{number}"
        number += 1
    return candidate


def most_complete(names: Iterable[str]) -> str:
    """The name to show: proper before descriptive, then the fullest."""
    return max(names, key=lambda n: (parse_name(n).is_proper, len(parse_name(n).words), len(n)))


def _titles_clash(one: str, other: str) -> bool:
    if not one or not other or one == other:
        return False
    genders = {_gender_of_title(one), _gender_of_title(other)} - {None}
    return len(genders) == 2 or {one, other} == {"mrs", "miss"}


def _gender_of_title(title: str) -> Gender | None:
    if title in _FEMALE_TITLES:
        return Gender.FEMALE
    return Gender.MALE if title in _MALE_TITLES else None


def _may_be_short_for(one: str, other: str) -> bool:
    """Tom and Thomas by convention, Alex and Alexander by spelling."""
    if _SHORT_FORMS.get(one, one) == _SHORT_FORMS.get(other, other):
        return True
    return one.startswith(other[:3]) or other.startswith(one[:3])


def _fold(word: str) -> str:
    return word.lower().replace("’", "'").rstrip(".")
