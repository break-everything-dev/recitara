"""Language model providers."""

from recitara.llm.config import LanguageModelConfig, ProviderInfo
from recitara.llm.providers import PROVIDERS, available_models, connect
from recitara.ports import LanguageModel

__all__ = [
    "LanguageModelConfig",
    "ProviderInfo",
    "create_language_model",
    "list_models",
    "list_providers",
]


def list_providers() -> list[ProviderInfo]:
    """Return every provider, most recommended first."""
    return [provider.info for provider in PROVIDERS.values()]


def create_language_model(config: LanguageModelConfig) -> LanguageModel:
    """Return a client for ``config``. Does not contact the service yet."""
    return connect(config)


def list_models(config: LanguageModelConfig) -> list[str]:
    """Ask the service which models it offers: for Ollama, the ones already installed.

    Contacts the service, so it raises ``LanguageModelError`` if that is not running or
    refuses the key.
    """
    return available_models(config)
