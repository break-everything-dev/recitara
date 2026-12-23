"""How the ways to have a book read first are presented."""

from recitara.contract.services import NO_MODEL, ProviderEntry

__all__ = ["BY_HAND", "NO_MODEL", "describe_provider", "has_models", "has_own_address"]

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
