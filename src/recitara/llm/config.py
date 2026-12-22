"""What the user chooses about language models."""

from pydantic import Field

from recitara.domain.base import Model


class LanguageModelConfig(Model):
    """Which model to use and how to reach it."""

    provider: str
    """``anthropic``, ``openai``, ``ollama``, ``openai-compatible`` or ``relay``."""
    model: str = ""
    base_url: str = ""
    """Address of the service. For ``relay``: the folder for prompts and answers."""
    api_key: str = Field(default="", repr=False)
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
