"""Flite: three recorded readers from Carnegie Mellon, rebuilt from small fragments."""

from collections.abc import Mapping, Sequence

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, Timbre, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.notations import arpabet
from recitara.pronunciation.sounds import parse
from recitara.tts.base import CastFromCards, number
from recitara.tts.foretelling import from_flite
from recitara.tts.letters import to_ascii
from recitara.tts.marked import fenced, has_fences, without_fences
from recitara.tts.matching import Candidate
from recitara.tts.programs import Command, print_about, program_status, speak_to_file
from recitara.tts.residual import shaping_for


def _reader(
    name: str, gender: Gender, age: int, accent: str, pitch_hz: float, timbre: Timbre
) -> VoiceCard:
    return VoiceCard(
        id=name.lower(),
        name=name,
        gender=gender,
        age=age,
        accent=accent,
        pitch_hz=pitch_hz,
        timbre=(timbre,),
        quality=0.3,
    )


_READERS = (
    _reader("SLT", Gender.FEMALE, 30, "en-US", 168, Timbre.CRISP),
    _reader("RMS", Gender.MALE, 40, "en-US", 100, Timbre.DARK),
    _reader("AWB", Gender.MALE, 35, "en-GB (Scottish)", 125, Timbre.BRIGHT),
)


class FliteEngine(CastFromCards):
    """Runs the ``flite`` program."""

    info = EngineInfo(
        id="flite",
        name="Flite",
        tier=EngineTier.CLASSIC,
        summary="Three recorded readers. Easier on the ear than eSpeak, still clearly dated.",
        licence="BSD-style. Finished audio may be sold.",
        homepage="https://github.com/festvox/flite",
        capabilities=EngineCapabilities(
            pace=True, deterministic=True, phonemes=True, max_chars=1000, parallel_requests=2
        ),
        download_mb=15,
        realtime_factor=0.02,
        tested=True,
        automatic=True,
        recommended_for="Very small casts on computers without room for Piper.",
    )

    def status(self) -> EngineStatus:
        """Look for the program."""
        return program_status(
            "flite",
            package="flite",
            elsewhere="Install Flite: brew install flite on macOS, or build it from "
            "https://github.com/festvox/flite",
        )

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Ask the program for its phones."""
        if not words or not self.status().available:
            return {}
        text = to_ascii(". ".join(words) + ".\n", self.info.name)
        printed = print_about(
            self.info.name,
            text,
            lambda script: Command(["flite", "-ps", "-o", "none", "-f", str(script)]),
        )
        return from_flite(words, printed)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The three readers."""
        return _READERS if language.startswith("en") else ()

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={"voice": match.card.id, "speed": round(design.pace.value, 3)},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        """Fence the phonemes: they go into markup, in which the text has to be protected."""
        return fenced(arpabet(parse(ipa)))

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        speed = number(request.voice.params, "speed", 1.0) * request.delivery.pace
        settings = [
            "-voice", self._known_voice(request.voice),
            "--setf", f"duration_stretch={1 / speed:.3f}",
        ]  # fmt: skip
        if has_fences(text):
            plain = text.replace("&", " and ").replace("<", " ").replace(">", " ")
            text = without_fences(plain, lambda phones: f'<phoneme ph="{phones}">x</phoneme>')
            text = f"<speak>{text}</speak>"
            settings.append("-ssml")
        return speak_to_file(
            self.info.name,
            to_ascii(text, self.info.name),
            lambda script, sound: Command(["flite", *settings, "-o", str(sound), str(script)]),
        )
