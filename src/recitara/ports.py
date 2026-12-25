"""The seams of the system: what features need from the outside world.

Features depend on these protocols, never on a concrete service. That is what lets the
same pipeline run with a cloud model, a local one, or a fake in a unit test.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel

from recitara.domain.delivery import Delivery
from recitara.domain.engine import EngineInfo, EngineStatus
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign

if TYPE_CHECKING:  # The errors below are needed where numpy would only cost time.
    from recitara.domain.clip import AudioClip

ModelT = TypeVar("ModelT", bound=BaseModel)


class RecitaraError(Exception):
    """Base class for failures we can explain. The message is shown to the user as is."""


class EngineUnavailableError(RecitaraError):
    """The speech engine cannot run: not installed, no key, no GPU."""


class LanguageModelError(RecitaraError):
    """The language model could not be reached or did not return a usable answer."""


class UnusableAnswerError(LanguageModelError):
    """The model answered, but not in a form we can use, even after a second try.

    Unlike other failures this one is about a single request, so a caller may go on with
    a smaller question or without the model.
    """


class CancelledByUserError(RecitaraError):
    """The user stopped the job."""


# --- Progress ------------------------------------------------------------------------


@runtime_checkable
class Progress(Protocol):
    """Receives progress and relays cancellation. Call it often; it is cheap."""

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        """Report that ``done`` of ``total`` units of ``stage`` are finished.

        Raises ``CancelledByUserError`` if the user asked to stop.
        """
        ...


class NullProgress:
    """Ignores everything. The default for library use and tests."""

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        """Do nothing."""


# --- Language models -----------------------------------------------------------------


@runtime_checkable
class LanguageModel(Protocol):
    """A chat model that can answer in a given structure."""

    @property
    def name(self) -> str:
        """Identifies provider and model, e.g. ``ollama:qwen3:8b``. Used in cache keys."""
        ...

    @property
    def context_tokens(self) -> int:
        """Usable context window. Decides how much of the book goes into one request."""
        ...

    def complete(
        self, *, system: str, prompt: str, schema: type[ModelT], max_output_tokens: int = 4096
    ) -> ModelT:
        """Return an instance of ``schema``.

        Implementations validate the answer, retry once with the validation error if it is
        malformed, and raise ``LanguageModelError`` after that.
        """
        ...


@dataclass(frozen=True, slots=True)
class HandQuestion:
    """A question that a person carries to a chat window and back."""

    number: int
    text: str
    prompt_file: Path
    answer_file: Path
    refused: str = ""
    """Why the answer they gave last cannot be used. The question is still the same."""
    note: str = ""
    """What became of the question before this one, if none of its answers could be used."""


@runtime_checkable
class AnsweredByHand(Protocol):
    """A language model behind which sits a person, who has to be told and may give up."""

    while_waiting: Callable[[HandQuestion], None]
    """Called when a question starts to wait and then every second. It may raise to stop."""


# --- Speech --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SaidAs:
    """How one word of a request sounds, for words an engine cannot be expected to know."""

    start: int
    end: int
    ipa: str
    """In the International Phonetic Alphabet, as ``recitara.pronunciation.sounds`` writes it."""
    respelling: str = ""
    """For engines that take letters only: 'shivawn'. Empty if the word is best left alone."""
    on_purpose: bool = False
    """No word, but letters that the page names, or an attempt of somebody who stammers. An actor
    who reads the line sees that without being told."""


@dataclass(frozen=True, slots=True)
class SpeechRequest:
    """One utterance."""

    text: str
    """What to say, already in spoken form (numbers and abbreviations expanded)."""
    voice: EngineVoice
    delivery: Delivery = field(default_factory=Delivery)
    language: str = "en"
    seed: int = 0
    previous_text: str = ""
    """Text just before, for engines that use context for intonation. Never spoken."""
    next_text: str = ""
    sounds: tuple[SaidAs, ...] = ()
    """Words of ``text`` whose sound is known, in order. An engine that takes phonemes must use
    ``ipa``, any other the respelling."""


@runtime_checkable
class SpeechEngine(Protocol):
    """Turns text into speech. See ``docs/engines.md`` for how to add one."""

    @property
    def info(self) -> EngineInfo:
        """Static description. Must not load models or touch the network."""
        ...

    def status(self) -> EngineStatus:
        """Say whether the engine is usable now. Quick, and never raises."""
        ...

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """Ready-made voices, best first. May be empty for voice-design engines."""
        ...

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        """Turn a design into a concrete voice that is audibly different from ``taken``."""
        ...

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        """Say it. Mono, at the engine's native rate, without applying ``shaping``."""
        ...

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Say in phonetic script how it would read words by itself, those it can tell.

        Quick, and without loading a model. Most engines cannot tell and return nothing.
        """
        ...

    def close(self) -> None:
        """Release models and processes. Safe to call twice, and from another thread.

        A request in progress then ends with ``CancelledByUserError``, at once or after the
        current sentence. The engine can be used again afterwards.
        """
        ...


# --- Recognition ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class HeardWord:
    """One recognised word with its position in the clip."""

    text: str
    start_s: float
    end_s: float
    confidence: float = 1.0


@runtime_checkable
class Recogniser(Protocol):
    """Turns speech back into text, to check it."""

    @property
    def name(self) -> str:
        """E.g. ``faster-whisper:small.en``."""
        ...

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        """Return the words heard, in order."""
        ...


# --- Sounds --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SoundAsset:
    """A sound ready to be mixed, with the paperwork that lets us use it."""

    id: str
    title: str
    clip: AudioClip
    """Stereo. Loudness-normalised, so mix levels mean the same for every asset."""
    loopable: bool
    licence: str
    author: str = ""
    source_url: str = ""
    """The page that describes the sound and states its licence."""
    server: str = ""
    """Where the file was downloaded from, if anywhere. That need not be where the page is."""
    synthetic: bool = False
    """True if generated by our own code rather than recorded."""
    whole: bool = False
    """True if it makes sense only when heard to its end, like a clock striking twelve."""


@dataclass(frozen=True, slots=True)
class SoundWish:
    """What ``SoundLibrary.find`` is going to be asked."""

    description: str
    loop: bool
    seed: int = 0


@runtime_checkable
class SoundLibrary(Protocol):
    """Finds a sound for a plain-words description."""

    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        """Return the best match, or ``None`` if nothing would fit.

        ``loop`` asks for a bed that can run for minutes; otherwise a one-off event. The
        same description and seed always return the same asset.
        """
        ...
