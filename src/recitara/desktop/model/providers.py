"""How the ways to have a book read first are presented."""

from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.services import NO_MODEL, ProviderEntry
from recitara.contract.wording.format import join

BY_HAND = "relay"
"""The provider with which a person carries questions to a chat window."""


def describe_provider(provider: ProviderEntry) -> tuple[str, str]:
    """Return a name and a sentence about it."""
    if provider.id != BY_HAND:
        return provider.name, provider.note
    return (
        "By hand, with a chat you already have",
        "You copy each question into ChatGPT, Claude or any other chat and paste the answer "
        "back. No key needed.",
    )


def has_own_address(provider: ProviderEntry) -> bool:
    """Whether to ask for an address: servers of your own have one, known services do not."""
    return provider.id in {"openai-compatible", "ollama"}


def has_models(provider: ProviderEntry) -> bool:
    """Whether there is a model to choose. Whoever carries the questions decides that alone."""
    return provider.id != BY_HAND


class Reader(NamedTuple):
    """One answer to "Who reads the book first?"."""

    id: str
    name: str
    about: str


WITHOUT_MODEL = Reader(
    NO_MODEL,
    "Without AI",
    "Follows quotation marks and “said Alice”. Quick and private, but misses a lot.",
)


def readers(providers: Sequence[ProviderEntry], chosen: str) -> list[Reader]:
    """Return who can read a book now, and whoever was chosen even if they cannot any more."""
    ready = [p for p in providers if p.configured or p.id == chosen]
    return [*(Reader(p.id, *describe_provider(p)) for p in ready), WITHOUT_MODEL]


def without_key(providers: Sequence[ProviderEntry]) -> str:
    """Return "OpenAI and Gemini can be used after you add a key.", or nothing."""
    names = [p.name for p in providers if not p.configured]
    return f"{join(names)} can be used after you add a key." if names else ""


def model_names(provider: ProviderEntry, offered: Sequence[str]) -> list[str]:
    """Return the models to suggest: those we know to be good first, then all the others."""
    return list(dict.fromkeys([*provider.models, *offered]))
