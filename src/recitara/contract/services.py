"""Speech engines, language models, settings and the catalogue."""

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.engine import EngineInfo, EngineStatus

NO_MODEL = "none"
KEY_IS_SET = "set"


class Health(Model):
    """Which service this is, and whether the basics are in place."""

    version: str
    pid: int
    ffmpeg: bool = Field(description="Whether the ffmpeg program was found")
    ffmpeg_help: str = Field(default="", description="How to install it, if it was not")


class EngineEntry(Model):
    """An engine and whether it can be used now."""

    info: EngineInfo
    status: EngineStatus


class ProviderEntry(Model):
    """A language model provider as the settings page shows it."""

    id: str
    name: str
    models: tuple[str, ...]
    default_model: str
    configured: bool
    needs_key: bool
    base_url: str
    note: str = ""


class Preferences(Model):
    """What a new project or a new analysis starts with."""

    engine: str = Field(default="auto", description="Speech engine id, or 'auto'")
    llm_provider: str = Field(
        default=NO_MODEL, description="Language model provider; 'none' reads by rules only"
    )
    llm_model: str = Field(default="", description="Empty: the provider's default")
    llm_base_url: str = ""
    llm_context_tokens: int | None = Field(default=None, ge=1024)
    speech_base_url: str = Field(
        default="", description="Address of the 'openai-compatible' speech server, with /v1"
    )
    allow_sound_download: bool = True
    sound_folder: str = Field(default="", description="A folder of your own sounds")


class ConfigView(Preferences):
    """The configuration as it may be shown: for keys only whether they are set."""

    keys: dict[str, str]


class ConfigUpdate(Preferences):
    """New defaults. What is left out stays as it is."""

    keys: dict[str, str] = Field(
        default_factory=dict,
        description="By service. 'set' leaves a key alone, an empty text forgets it",
        repr=False,
    )


class CatalogueEntry(Model):
    """One book in Project Gutenberg."""

    id: int
    title: str
    author: str = ""
    language: str = "en"
    url: str
