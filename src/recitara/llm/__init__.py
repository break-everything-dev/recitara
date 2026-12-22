"""Language model providers."""

from recitara.domain.base import Model
from recitara.ports import LanguageModel


class LanguageModelConfig(Model):
    """Which model to use and how to reach it."""

    provider: str
    """``anthropic``, ``openai``, ``ollama``, ``openai-compatible`` or ``relay``."""
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    context_tokens: int | None = None
    timeout_s: float = 600


class ProviderInfo(Model):
    """A provider the user can pick."""

    id: str
    name: str
    needs_key: bool
    default_model: str
    suggested_models: tuple[str, ...] = ()
    base_url: str = ""
    note: str = ""


def list_providers() -> list[ProviderInfo]:
    """Return every provider, most recommended first."""
    raise NotImplementedError


def create_language_model(config: LanguageModelConfig) -> LanguageModel:
    """Return a client for ``config``. Does not contact the service yet."""
    raise NotImplementedError
