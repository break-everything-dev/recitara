"""What all speech engines share, so that one engine is one short module.

An engine provides ``info``, ``status``, ``voices`` and ``_speak``. If it has ready-made
voices, it derives from ``CastFromCards`` too and says in ``_engine_voice`` how to use one.
Casting, splitting long text, tidy edges and one-at-a-time access come from here.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from threading import BoundedSemaphore
from typing import Protocol, runtime_checkable

from pydantic import JsonValue

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineInfo, EngineStatus
from recitara.domain.languages import language_name, primary
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import (
    CancelledByUserError,
    EngineUnavailableError,
    Progress,
    SaidAs,
    SpeechRequest,
)
from recitara.tts.clips import SpeechError, join, trim_silence
from recitara.tts.letters import respell_foreign_letters
from recitara.tts.marked import MarkedText, respelt
from recitara.tts.matching import Candidate, HeardVoice, best_match, singles
from recitara.tts.residual import pitch_of


@runtime_checkable
class Installable(Protocol):
    """An engine that ``recitara engines install`` can set up."""

    def install(self, progress: Progress) -> None:
        """Download or build whatever is missing."""
        ...

    def remove(self) -> None:
        """Delete everything ``install`` created."""
        ...


class Engine(ABC):
    """Base class of every engine. Satisfies ``ports.SpeechEngine``."""

    info: EngineInfo
    reads_every_script = False
    """Whether the engine itself can pronounce a Greek word in an English sentence."""

    sounds_in_direction = False
    """Whether ``_speak`` puts the sounds of words into its direction. The text then stays."""

    def __init__(self) -> None:
        self._turns = BoundedSemaphore(self.info.capabilities.parallel_requests)
        self._closings = 0

    @abstractmethod
    def status(self) -> EngineStatus:
        """Say whether the engine is usable now."""

    @abstractmethod
    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """Ready-made voices, best first."""

    @abstractmethod
    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        """Turn a design into a voice that is audibly different from ``taken``."""

    @abstractmethod
    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        """Say ``text``, which is all or part of ``request.text``, within ``max_chars``."""

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        """Say it, in several requests if the text is longer than the engine can take."""
        self._require_language(request.language)
        marked = MarkedText(request.text, request.sounds)
        if not self.reads_every_script:
            language = primary(request.language)
            marked = marked.between(lambda text: respell_foreign_letters(text, language))
        clips = []
        before = self._closings
        with self._turns:
            for piece in marked.split(self.info.capabilities.max_chars - 1):
                if self._closings != before:
                    raise CancelledByUserError(f"{self.info.name} was stopped.")
                line = self._with_sounds(piece, request)
                clips.append(trim_silence(self._speak(line, request)))
        if not clips or any(len(clip.samples) == 0 for clip in clips):
            raise SpeechError(f"{self.info.name} produced no sound for: {request.text[:80]!r}")
        return join(clips)

    def _with_sounds(self, line: MarkedText, request: SpeechRequest) -> str:
        """Write the words whose sounds are known the way ``_speak`` wants them."""

        def written(said: SaidAs) -> str:
            word = line.text[said.start : said.end]
            if said.ipa and self.sounds_in_direction:
                return word
            return (said.ipa and self._phonemes(said.ipa, request)) or respelt(said, word)

        return line.written(written)

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        """Return what tells this engine the sounds of a word, or ``""`` if nothing does.

        Engines that take phonemes override this and say so in their capabilities. The others
        get the word respelt.
        """
        return ""

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Say how it would read words by itself. Engines with a stage for phonemes know."""
        return {}

    def runs_here(self) -> bool:
        """Whether this engine exists for this operating system at all."""
        return True

    def close(self) -> None:
        """Release models and processes, also from another thread.

        A request in progress ends with ``CancelledByUserError``, at once if the engine can
        be interrupted and otherwise after the current sentence.
        """
        self._closings += 1
        self._release()

    def _release(self) -> None:  # noqa: B027 - optional on purpose
        """Let go of whatever takes memory. Engines that hold nothing need not override it."""

    def _require_available(self) -> None:
        """Fail with instructions rather than with an import error."""
        status = self.status()
        if not status.available:
            raise EngineUnavailableError(f"{status.reason} To fix it: {status.fix}")

    def _require_language(self, language: str) -> None:
        if not self.info.capabilities.speaks(language):
            known = ", ".join(map(language_name, self.info.capabilities.languages))
            raise EngineUnavailableError(
                f"{self.info.name} cannot read {language_name(language)}, only {known}."
            )


class CastFromCards(Engine):
    """An engine that casts by choosing among ready-made voices."""

    @abstractmethod
    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        """Turn the casting decision into this engine's settings."""

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        """Pick the voice that fits best and is not in use yet."""
        candidates = self._candidates(design)
        if not candidates:
            self._require_available()
            raise EngineUnavailableError(f"{self.info.name} offers no voices to choose from.")
        heard = [self._heard(voice) for voice in taken if voice.engine == self.info.id]
        return self._engine_voice(best_match(design, candidates, heard, seed=seed), design)

    def _candidates(self, design: VoiceDesign) -> list[Candidate]:
        """What to choose from. Engines that can blend offer blends as well."""
        return singles(self.voices())

    def _parts(self, voice: EngineVoice) -> Mapping[str, float]:
        """The ready-made voices inside ``voice`` and their shares."""
        return {str(voice.params.get("voice", "")): 1.0}

    def _known_voice(self, voice: EngineVoice) -> str:
        """Return the name of the ready-made voice, but only if it is one of ours.

        A cast can come from a stranger, and names end up in commands and addresses.
        """
        name = str(voice.params.get("voice", ""))
        if all(card.id != name for card in self.voices()):
            raise SpeechError(
                f"{self.info.name} has no voice called {name!r}. Cast the character again."
            )
        return name

    def _heard(self, voice: EngineVoice) -> HeardVoice:
        parts = self._parts(voice)
        pitches = {card.id: pitch_of(card) for card in self.voices() if card.id in parts}
        if set(pitches) != set(parts):  # a voice that has since been withdrawn
            return HeardVoice(parts)
        average = sum(share * pitches[name] for name, share in parts.items())
        return HeardVoice(parts, average * 2 ** (voice.shaping.pitch_semitones / 12))


def number(params: Mapping[str, JsonValue], key: str, default: float) -> float:
    """Read a numeric engine parameter that may have been edited by hand."""
    value = params.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SpeechError(f"The voice setting '{key}' should be a number, not {value!r}.")
    return float(value)
