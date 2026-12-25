"""Pocket TTS by Kyutai: lively readers that need no graphics card.

Runs in a worker because it brings PyTorch along. Voice cloning exists, but its weights
are only given out to people who sign in and agree to terms, so we offer the presets.
"""

from collections.abc import Sequence

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.tts.base import CastFromCards
from recitara.tts.matching import Candidate
from recitara.tts.residual import shaping_for
from recitara.tts.voicedata import load_voices
from recitara.tts.worker.engine import IsolatedEngine
from recitara.tts.worker.environment import PrivateEnvironment


class PocketEngine(CastFromCards, IsolatedEngine):
    """Drives ``worker/guests/pocket.py``."""

    info = EngineInfo(
        id="pocket",
        name="Pocket TTS",
        tier=EngineTier.LOCAL,
        summary="Natural, slightly spontaneous readers at real time without a graphics card. "
        "A small cast: 19 voices.",
        licence="Code MIT, model CC BY 4.0 by Kyutai. Finished audio may be sold, with the credit "
        "that credits.txt gives.",
        credit="Voices of Pocket TTS by Kyutai, https://huggingface.co/kyutai/pocket-tts, several "
        "of them modelled on the CSTR VCTK Corpus (University of Edinburgh). Both are under "
        "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
        homepage="https://github.com/kyutai-labs/pocket-tts",
        capabilities=EngineCapabilities(max_chars=400),
        download_mb=1250,
        hosts=("huggingface.co", "pypi.org", "download.pytorch.org"),
        realtime_factor=0.5,
        tested=True,
        automatic=True,
        recommended_for="A lighter, more conversational sound than Kokoro on a good processor.",
    )
    # Version 4.0.1 allows tokenizers 1.0 but does not work with it.
    environment = PrivateEnvironment(
        "pocket", builds=("cu130", "cu126"), before=("pocket-tts==4.0.1", "tokenizers<1")
    )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The English presets whose recordings may be used commercially."""
        table = load_voices("pocket") if language.startswith("en") else ()
        return [voice.card for voice in table]

    def _download_params(self) -> dict[str, list[str]]:
        # All presets, so that casting never has to wait for the network.
        return {"voices": [card.id for card in self.voices()]}

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={"voice": match.card.id},
            shaping=shaping_for(design, match.card, native_pace=False),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        voice = self._known_voice(request.voice)
        return self._ask("speak", {"text": text, "voice": voice, "seed": request.seed})
