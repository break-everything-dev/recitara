"""The providers we know, their addresses and sensible models to start with.

Model names and windows were checked against each vendor's documentation in December 2026.
Any other name the service knows works too; this is a menu, not a fence.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from recitara.llm.anthropic import BASE_URL as ANTHROPIC_URL
from recitara.llm.anthropic import AnthropicModel
from recitara.llm.config import LanguageModelConfig, ProviderInfo
from recitara.llm.http import Service
from recitara.llm.ollama import OLLAMA_URL, START_HINT, OllamaModel, installed_models
from recitara.llm.openai import OPENAI_URL, ChatCompletionsModel
from recitara.llm.relay import RelayModel
from recitara.paths import home_dir
from recitara.ports import LanguageModel, LanguageModelError

_A_DAY_S = 24 * 60 * 60.0


@dataclass(frozen=True, slots=True)
class _Provider:
    info: ProviderInfo
    context_tokens: int
    """Window to assume when the user does not say. Deliberately modest for local servers."""
    connect: Callable[[LanguageModelConfig, int], LanguageModel]


def _anthropic(config: LanguageModelConfig, context_tokens: int) -> LanguageModel:
    return AnthropicModel(_anthropic_service(config), config.model, context_tokens)


def _anthropic_service(config: LanguageModelConfig) -> Service:
    return Service(
        "Anthropic",
        config.base_url,
        headers=AnthropicModel.headers(config.api_key),
        secret=config.api_key,
        timeout_s=config.timeout_s,
    )


def _openai(config: LanguageModelConfig, context_tokens: int) -> LanguageModel:
    return ChatCompletionsModel(
        _chat_service(config),
        config.model,
        context_tokens,
        provider=config.provider,
        hosted=config.provider == "openai",
    )


def _chat_service(config: LanguageModelConfig) -> Service:
    return Service(
        "OpenAI" if config.provider == "openai" else "The model server",
        config.base_url,
        headers=ChatCompletionsModel.headers(config.api_key),
        secret=config.api_key,
        timeout_s=config.timeout_s,
        start_hint="Start its server and check the address and port."
        if config.provider != "openai"
        else "",
    )


def _ollama(config: LanguageModelConfig, context_tokens: int) -> LanguageModel:
    return OllamaModel(_ollama_service(config), config.model, context_tokens)


def _ollama_service(config: LanguageModelConfig) -> Service:
    return Service("Ollama", config.base_url, timeout_s=config.timeout_s, start_hint=START_HINT)


def _relay(config: LanguageModelConfig, context_tokens: int) -> LanguageModel:
    folder = Path(config.base_url).expanduser() if config.base_url else home_dir() / "relay"
    # The usual limit is meant for machines.
    patience = config.timeout_s if "timeout_s" in config.model_fields_set else _A_DAY_S
    return RelayModel(folder, config.model, context_tokens, timeout_s=patience)


PROVIDERS: dict[str, _Provider] = {
    provider.info.id: provider
    for provider in (
        _Provider(
            ProviderInfo(
                id="anthropic",
                name="Anthropic (Claude)",
                needs_key=True,
                default_model="claude-sonnet-5-6",
                suggested_models=("claude-sonnet-5-6", "claude-haiku-5-5", "claude-opus-5-6"),
                base_url=ANTHROPIC_URL,
                note="The text of the book is sent to Anthropic. Sonnet reads a novel for a few "
                "dollars, Haiku for well under one.",
            ),
            context_tokens=1_000_000,
            connect=_anthropic,
        ),
        _Provider(
            ProviderInfo(
                id="openai",
                name="OpenAI",
                needs_key=True,
                default_model="gpt-6.2-sol",
                suggested_models=("gpt-6.2-sol", "gpt-6-luna", "gpt-6.3-astra"),
                base_url=OPENAI_URL,
                note="The text of the book is sent to OpenAI. Sol reads a novel for a few "
                "dollars, Luna for well under one.",
            ),
            context_tokens=1_000_000,
            connect=_openai,
        ),
        _Provider(
            ProviderInfo(
                id="ollama",
                name="Ollama (on this computer)",
                needs_key=False,
                default_model="qwen3.5:9b",
                suggested_models=("qwen3.5:9b", "gemma4:12b", "qwen3.8:27b", "qwen3.5:4b"),
                base_url=OLLAMA_URL,
                note="Free and private, as long as the model runs here: one whose name ends in "
                "“cloud” sends the text to ollama.com. Slow without a graphics card.",
            ),
            context_tokens=16_384,
            connect=_ollama,
        ),
        _Provider(
            ProviderInfo(
                id="openai-compatible",
                name="Another server that speaks OpenAI's language",
                needs_key=False,
                default_model="",
                base_url="http://localhost:1234/v1",
                note="LM Studio, llama.cpp, vLLM, OpenRouter and others. The text of the book is "
                "sent to the address you enter, wherever that is. Give it with /v1, and the "
                "model's name.",
            ),
            context_tokens=16_384,
            connect=_openai,
        ),
        _Provider(
            ProviderInfo(
                id="relay",
                name="By hand, through any chat window",
                needs_key=False,
                default_model="",
                note="Writes each question to a file. You paste it into a chat and save the "
                "answer. Tedious for a novel, fine for a story.",
            ),
            context_tokens=100_000,
            connect=_relay,
        ),
    )
}


def with_defaults(config: LanguageModelConfig) -> tuple[_Provider, LanguageModelConfig]:
    """Look up the provider and fill in what the user left open."""
    provider = PROVIDERS.get(config.provider)
    if provider is None:
        known = ", ".join(PROVIDERS)
        raise LanguageModelError(
            f"There is no language model provider called {config.provider!r}. Choose from {known}."
        )
    info = provider.info
    if info.needs_key and not config.api_key:
        raise LanguageModelError(f"{info.name} needs a key. Add it in the settings.")
    return provider, config.model_copy(
        update={
            "model": config.model or info.default_model,
            "base_url": config.base_url or info.base_url,
        }
    )


def connect(config: LanguageModelConfig) -> LanguageModel:
    """Return a client for ``config``."""
    provider, config = with_defaults(config)
    if not config.model and config.provider == "openai-compatible":
        raise LanguageModelError(
            "Which model should the server use? Enter its name, or pick one from the list."
        )
    return provider.connect(config, config.context_tokens or provider.context_tokens)


def available_models(config: LanguageModelConfig) -> list[str]:
    """Ask the service which models it has. Empty for providers that cannot say."""
    _, config = with_defaults(config)
    if config.provider == "relay":
        return []
    if config.provider == "ollama":
        return installed_models(_ollama_service(config))
    if config.provider == "anthropic":
        listing = _anthropic_service(config).get("/v1/models?limit=100")
    else:
        listing = _chat_service(config).get("/models")
    return [str(entry["id"]) for entry in listing.get("data") or [] if entry.get("id")]
