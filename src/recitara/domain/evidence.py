"""Provenance: what the book says, what we inferred, and where to check."""

from enum import StrEnum
from typing import Generic, TypeVar

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import SourceRef, Span

T = TypeVar("T")


class Basis(StrEnum):
    """How we came to believe something."""

    DOCUMENTED = "documented"
    """The book says so. Always carries evidence that was found in the text."""
    INFERRED = "inferred"
    """Deduced from what the book says. Always carries a reason."""
    DEFAULT = "default"
    """Nobody said; a neutral value was used."""
    USER = "user"
    """The user decided. Never overwritten by a new analysis."""


class Evidence(Model):
    """A quotation that was located in the text, so a reviewer can check it."""

    quote: str
    span: Span
    source: SourceRef


class Attributed(Model, Generic[T]):
    """A value together with how we know it."""

    value: T
    basis: Basis = Basis.DEFAULT
    confidence: float = Field(default=0.5, ge=0, le=1)
    reason: str = ""
    evidence: tuple[Evidence, ...] = ()
