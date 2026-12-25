"""Qwen3-TTS: invents a voice from a description, then keeps to it.

The one local engine that takes the character dictionary at its word. A model that follows
descriptions records a short reference clip once, when the part is cast; a second model
speaks every line in the voice of that clip, so the character never drifts.
"""

import hashlib
from collections.abc import Sequence
from pathlib import Path

import soundfile as sf

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.languages import language_name
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign, VoiceShaping
from recitara.paths import models_dir
from recitara.ports import SpeechRequest
from recitara.tts.clips import SpeechError, trim_silence
from recitara.tts.direction import describe_voice
from recitara.tts.worker.engine import IsolatedEngine
from recitara.tts.worker.environment import PrivateEnvironment

_REFERENCE_TEXT = (
    "It was a grey and quiet morning, and nobody in the village had lit a lamp. "
    "I remember it well, for I was the first to open the door and look outside."
)


class Qwen3Engine(IsolatedEngine):
    """Drives ``worker/guests/qwen3.py``."""

    info = EngineInfo(
        id="qwen3",
        name="Qwen3-TTS",
        tier=EngineTier.LOCAL,
        summary="Creates a voice for each character from its description, then speaks every "
        "line with it. The richest cast you can have without paying anyone.",
        licence="Apache-2.0. Finished audio may be sold.",
        homepage="https://github.com/QwenLM/Qwen3-TTS",
        capabilities=EngineCapabilities(
            voice_design=True,
            voice_cloning=True,
            languages=("en", "de", "fr", "es", "it", "pt", "ru", "ja", "ko", "zh"),
            max_chars=400,
        ),
        needs_gpu=True,
        download_mb=7400,
        hosts=("huggingface.co", "pypi.org", "download.pytorch.org"),
        realtime_factor=7,
        tested=True,
        recommended_for="Best local quality, on a recent graphics card.",
    )
    reads_every_script = True
    environment = PrivateEnvironment(
        "qwen3", builds=("cu130", "cu126"), before=("qwen-tts==0.1.1",)
    )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """None: every voice is made to measure."""
        return []

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        """Have the voice invented and keep a recording of it."""
        description = describe_voice(design)
        used = {voice.params.get("reference_audio") for voice in taken}
        # The same description with another seed is another person.
        while str(clip := _reference_clip(description, seed)) in used:
            seed += 1
        if not clip.exists():
            spoken = {"text": _REFERENCE_TEXT, "language": "English", "description": description}
            with self._turns:
                recording = trim_silence(self._ask("design", {**spoken, "seed": seed}))
            clip.parent.mkdir(parents=True, exist_ok=True)
            sf.write(clip, recording.samples, recording.sample_rate, subtype="PCM_16")
        return EngineVoice(
            engine=self.info.id,
            params={
                "reference_audio": str(clip),
                "reference_text": _REFERENCE_TEXT,
                "description": description,
            },
            shaping=VoiceShaping(),
            label=description.split(". ")[0],
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        params = request.voice.params
        reference = Path(str(params.get("reference_audio", "")))
        if not reference.is_file():
            raise SpeechError(
                f"The recording of this character's voice is missing ({reference.name}). "
                "Cast the character again."
            )
        return self._ask(
            "speak",
            {
                "text": text,
                "language": language_name(request.language),
                "reference_audio": str(reference),
                "reference_text": str(params.get("reference_text", _REFERENCE_TEXT)),
                "seed": request.seed,
            },
        )


def _reference_clip(description: str, seed: int) -> Path:
    name = hashlib.sha256(f"{description}|{seed}".encode()).hexdigest()[:16]
    return models_dir() / "voices" / f"qwen3-{name}.wav"
