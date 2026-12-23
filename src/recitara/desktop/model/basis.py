"""How we say where a piece of knowledge comes from."""

from typing import NamedTuple, TypeVar

from recitara.domain.evidence import Attributed, Basis

T = TypeVar("T")


class BasisWords(NamedTuple):
    """A label, and what it means."""

    label: str
    meaning: str


BASIS_WORDS = {
    Basis.DOCUMENTED: BasisWords("From the book", "The book says so, and we found the place."),
    Basis.INFERRED: BasisWords("Inferred", "Worked out from what the book says, with a reason."),
    Basis.USER: BasisWords("Your choice", "You decided. Another reading leaves it alone."),
    Basis.DEFAULT: BasisWords("Not stated", "The book gives no hint, so a neutral value is used."),
}


def chosen(value: T) -> Attributed[T]:
    """Change a value the way a person does: from now on it is theirs."""
    return Attributed(value=value, basis=Basis.USER, confidence=1)
