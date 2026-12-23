"""Piper: the fastest neural engine, with a thousand speakers in two small models.

The engine is GPL-3.0, so it is an optional extra that users install themselves
(decision 3).
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.notations import espeak_ipa
from recitara.pronunciation.sounds import parse
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import SpeechError, to_clip
from recitara.tts.downloads import DownloadedEngine, ModelFile
from recitara.tts.foretelling import from_espeak
from recitara.tts.marked import MarkedText
from recitara.tts.matching import Candidate
from recitara.tts.memory import give_back, open_model
from recitara.tts.residual import shaping_for
from recitara.tts.voicedata import MeasuredVoice, load_voices

_HOST = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en"
_BRITISH = "en_GB-vctk-medium"
_AMERICAN = "en_US-libritts_r-medium"
_SENTENCE_GAP_S = 0.2


def _files(voice: str, folder: str, model_sha256: str, config_sha256: str) -> tuple[ModelFile, ...]:
    url = f"{_HOST}/{folder}/{voice}.onnx"
    return (
        ModelFile(f"{voice}.onnx", url, model_sha256),
        ModelFile(f"{voice}.onnx.json", f"{url}.json", config_sha256),
    )


class PiperEngine(CastFromCards, DownloadedEngine):
    """Runs Piper in this process through ONNX Runtime."""

    info = EngineInfo(
        id="piper",
        name="Piper",
        tier=EngineTier.LOCAL,
        summary="Much faster than listening, even on an old computer, with a very large "
        "cast. Clear, but flatter and less human than Kokoro.",
        licence="Engine GPL-3.0, voices trained on CC BY 4.0 recordings (VCTK, LibriTTS-R). "
        "The LibriTTS voice started from one trained on a research-only corpus: check "
        "before selling audio made with it.",
        homepage="https://github.com/OHF-Voice/piper1-gpl",
        capabilities=EngineCapabilities(pace=True, phonemes=True, max_chars=400),
        download_mb=156,
        realtime_factor=0.065,
        tested=True,
        automatic=True,
        recommended_for="Old or weak computers, and quick drafts of a whole book.",
    )
    package = "piper_tts"
    files = (
        *_files(
            _BRITISH,
            "en_GB/vctk/medium",
            "fc3d92d266b1a6c03af2a38215e0eee430ca7fb360f641d7c3dcb17c7670c0f3",
            "8cc5a7678bf893c35cb6fde5d0812fb7e2b63e1eef54db250afd525277471f2d",
        ),
        *_files(
            _AMERICAN,
            "en_US/libritts_r/medium",
            "10bb85e071d616fcf4071f369f1799d0491492ab3c5d552ec19fb548fac13195",
            "b471dc60d2d8335e819c393d196d6fbf792817f40051257b269878505bc9afb3",
        ),
    )

    def __init__(self) -> None:
        super().__init__()
        self._models: dict[str, Any] = {}

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Ask the phoneme stage, which works without a voice."""
        if not self.status().available:
            return {}
        from piper_tts.phonemize_espeak import EspeakPhonemizer

        reader = EspeakPhonemizer()
        return from_espeak(
            {
                word: " ".join("".join(part) for part in reader.phonemize("en-us", word))
                for word in words
            }
        )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The speakers that passed our listening checks, best first."""
        return [voice.card for voice in _table()] if language.startswith("en") else []

    def _release(self) -> None:
        """Forget the models."""
        self._models.clear()
        give_back()

    def _parts(self, voice: EngineVoice) -> Mapping[str, float]:
        return {f"{voice.params.get('voice')}/{voice.params.get('speaker')}": 1.0}

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        model, speaker = match.card.id.split("/")
        natural = next(voice.pace for voice in _table() if voice.card.id == match.card.id)
        # More noise means livelier intonation, at the price of some clarity.
        liveliness = 0.25 + 0.35 * design.energy.value
        return EngineVoice(
            engine=self.info.id,
            params={
                "voice": model,
                "speaker": speaker,
                "length_scale": round(natural / design.pace.value, 3),
                "noise_scale": round(liveliness, 3),
            },
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _with_sounds(self, line: MarkedText, request: SpeechRequest) -> str:
        """Piper reads phonemes between double square brackets, so none may come from the page."""
        return super()._with_sounds(line.between(lambda t: t.replace("[[", "[ [")), request)

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        british = str(request.voice.params.get("voice")) == _BRITISH
        return f"[[ {espeak_ipa(parse(ipa), british=british)} ]]"

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        from piper_tts import SynthesisConfig

        params = request.voice.params
        model = self._load(str(params.get("voice")))
        speaker = model.config.speaker_id_map.get(str(params.get("speaker")))
        if speaker is None:
            raise SpeechError(f"Piper has no speaker called {params.get('speaker')!r}.")
        config = SynthesisConfig(
            speaker_id=speaker,
            length_scale=number(params, "length_scale", 1.0) / request.delivery.pace,
            noise_scale=number(params, "noise_scale", 0.4),
            normalize_audio=False,
            sentence_silence=_SENTENCE_GAP_S,
        )
        chunks = [chunk.audio_float_array for chunk in model.synthesize(text, config)]
        return to_clip(np.concatenate(chunks) if chunks else np.zeros(0), model.config.sample_rate)

    def _load(self, voice: str) -> Any:
        if voice not in self._models:
            self._require_available()
            path = next((f.path for f in self.files if f.name == f"{voice}.onnx"), None)
            if path is None:
                raise SpeechError(f"Piper has no voice called {voice!r}.")
            from piper_tts import PiperConfig, PiperVoice

            config = json.loads(Path(f"{path}.json").read_text(encoding="utf-8"))
            self._models[voice] = PiperVoice(
                session=open_model(path), config=PiperConfig.from_dict(config)
            )
        return self._models[voice]


def _table() -> tuple[MeasuredVoice, ...]:
    return load_voices("piper")
