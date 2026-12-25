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
    text_goes_to: str = Field(
        default="",
        description="The host that gets the text of the book; empty if it stays on this computer",
    )


class Preferences(Model):
    """What a new project or a new analysis starts with.

    The descriptions are what people read in `recitara config` (``contract.settings``).
    """

    engine: str = Field(
        default="auto",
        description="The speech engine new books start with. auto takes the best one that is "
        "ready and can read the language.",
        json_schema_extra={"accepts": "auto, or an id from `recitara engines`"},
    )
    llm_provider: str = Field(
        default=NO_MODEL,
        description="Who finds out which character says what: a language model on this "
        "computer or a service, or nobody. none goes by simple rules.",
        json_schema_extra={
            "accepts": "none, ollama, anthropic, openai, openai-compatible or relay"
        },
    )
    llm_model: str = Field(
        default="",
        description="Which model of that provider reads the book.",
        json_schema_extra={"accepts": "a name such as qwen3.5:9b, or nothing for the usual one"},
    )
    llm_base_url: str = Field(
        default="",
        description="Where the language model is, if not at its usual address. "
        "openai-compatible needs it; for relay it is the folder the questions are written to.",
        json_schema_extra={
            "accepts": "an address such as http://localhost:1234/v1, or nothing for the usual one"
        },
    )
    llm_context_tokens: int | None = Field(
        default=None,
        ge=1024,
        description="How much text the language model can take in at once, in tokens of about "
        "four letters. Set it to what your own server was started with; more means fewer "
        "questions.",
    )
    speech_base_url: str = Field(
        default="",
        description="Where your own speech server is. Only the engine openai-compatible uses it.",
        json_schema_extra={"accepts": "an address such as http://localhost:8880/v1, or nothing"},
    )
    speech_model: str = Field(
        default="",
        description="Which model your own speech server uses for new voices. Only the engine "
        "openai-compatible uses it.",
        json_schema_extra={"accepts": "a name the server knows, or nothing for tts-1"},
    )
    allow_sound_download: bool = Field(
        default=True,
        description="Whether recordings of background sounds are fetched from the internet "
        "(huggingface.co, upload.wikimedia.org) when a book needs them. Off, Recitara makes its "
        "own sounds.",
    )
    sound_folder: str = Field(
        default="",
        description="A folder with sounds of your own. It is searched first; name the files "
        "after what they are, such as “church bells.wav”.",
        json_schema_extra={"accepts": "the path of a folder, or nothing"},
    )
    offline: bool = Field(
        default=False,
        description="Whether Recitara stays off the internet altogether. On, it uses only what is "
        "on this computer, and what would need more says so instead of trying. The environment "
        "variable RECITARA_OFFLINE does the same and beats this.",
    )


class ConfigView(Preferences):
    """The configuration as it may be shown: for keys only whether they are set."""

    keys: dict[str, str]
    key_store: str = Field(
        default="",
        description="What keeps the keys, e.g. 'the Keychain of macOS'. Empty if this computer has "
        "no credential store, so that they could only lie in a file",
    )
    keys_to_move: tuple[str, ...] = Field(
        default=(),
        description="Names of keys that still lie in a file, because the credential store has not "
        "answered yet. They move there when the service starts and the store is open",
    )


class ConfigUpdate(Preferences):
    """New defaults. What is left out stays as it is."""

    keys: dict[str, str] = Field(
        default_factory=dict,
        description="By service. 'set' leaves a key alone, an empty text forgets it",
        repr=False,
    )
    key_store: str = Field(
        default="", description="Has no effect. Taken so that what was read can be sent back"
    )
    keys_to_move: tuple[str, ...] = Field(
        default=(), description="Has no effect. Taken so that what was read can be sent back"
    )
    keys_in_file: bool = Field(
        default=False,
        description="Agree that keys are kept in a file that only the user can read, where there "
        "is no credential store. Without it they are refused there",
    )


class CatalogueEntry(Model):
    """One book in Project Gutenberg."""

    id: int
    title: str
    author: str = ""
    language: str = "en"
    url: str
