"""Pico: one clean, calm woman. The most pleasant of the classic engines."""

import sys
from collections.abc import Sequence
from pathlib import Path

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, Timbre, VoiceCard, VoiceDesign
from recitara.extras import recitara_command
from recitara.ports import SpeechRequest
from recitara.pronunciation.notations import xsampa
from recitara.pronunciation.sounds import SPACE, parse
from recitara.tts.base import CastFromCards, number
from recitara.tts.letters import require_latin
from recitara.tts.marked import fenced, without_fences, without_hyphens_at_fences
from recitara.tts.matching import Candidate
from recitara.tts.programs import Command, program_status, speak_to_file
from recitara.tts.residual import shaping_for

_VOICES = tuple(
    VoiceCard(
        id=accent,
        name=f"Pico ({accent})",
        gender=Gender.FEMALE,
        age=35,
        accent=accent,
        pitch_hz=pitch_hz,
        timbre=(Timbre.SMOOTH, Timbre.DARK),
        quality=0.4,
    )
    for accent, pitch_hz in (("en-GB", 180), ("en-US", 166))
)


class PicoEngine(CastFromCards):
    """Runs the ``pico2wave`` program."""

    info = EngineInfo(
        id="pico",
        name="SVOX Pico",
        tier=EngineTier.CLASSIC,
        summary="One clear, pleasant woman in two accents. Cannot play a cast.",
        licence="Apache-2.0, language data distributed without source. Finished audio may be sold.",
        homepage="https://github.com/ihuguet/picotts",
        capabilities=EngineCapabilities(
            pace=True, deterministic=True, phonemes=True, max_chars=2000, parallel_requests=2
        ),
        download_mb=5,
        realtime_factor=0.01,
        tested=True,
        recommended_for="Single-reader productions on the weakest computers.",
    )

    def runs_here(self) -> bool:
        """Pico is packaged for Linux only."""
        return sys.platform == "linux"

    def status(self) -> EngineStatus:
        """Look for the program."""
        return program_status(
            "pico2wave",
            package="libttspico-utils",
            elsewhere="Pico is packaged for Linux only. "
            f"Try: {recitara_command('engines install piper')}",
        )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The same woman, British and American."""
        return _VOICES if language.startswith("en") else ()

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={"voice": match.card.id, "speed": round(design.pace.value, 3)},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        """Fence the phonemes, because ``_speak`` removes all markup that is not its own.

        Every word gets a tag of its own: several in one, as in 'F B I', are run together.
        """
        british = str(request.voice.params.get("voice")) == "en-GB"
        words = xsampa(parse(ipa), british=british).split(SPACE)
        return SPACE.join(fenced(word) for word in words)

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        voice = self._known_voice(request.voice)
        speed = number(request.voice.params, "speed", 1.0) * request.delivery.pace
        require_latin(text, self.info.name)
        # Pico only takes text as an argument, where markup also protects a leading dash. It
        # reads entities such as &amp; aloud, so angle brackets have to go instead.
        plain = without_hyphens_at_fences(text.translate({ord("<"): " ", ord(">"): " "}))
        plain = without_fences(plain, lambda sounds: f'<phoneme alphabet="xsampa" ph="{sounds}"/>')
        marked_up = f'<speed level="{round(speed * 100)}">{plain}</speed>'

        def command(_script: Path, sound: Path) -> Command:
            return Command(["pico2wave", "-l", voice, "-w", str(sound), marked_up])

        return speak_to_file(self.info.name, text, command)
