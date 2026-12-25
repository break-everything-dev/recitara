"""Piper: the fastest neural engine, with a hundred speakers in a few small models.

The engine is GPL-3.0, so it is an optional extra that users install themselves
(decision 3).

It comes twice. The ordinary cast was trained on recordings that anybody may use, down to the
model that training began with. The large American cast has 140 people more, but its training
began with a voice made of recordings for research only. Whoever wants it chooses it by name.
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.extras import recitara_command
from recitara.ports import EngineUnavailableError, SpeechRequest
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

_HOST = "https://huggingface.co/rhasspy/piper-voices/resolve/6f75de497640247e030d7607ac2a5fe335b6f8e9/en"
"""A fixed revision: its makers train voices anew and withdraw them, and ours were measured."""
_BRITISH = "en_GB-vctk-medium"
_AMERICAN = "en_US-libritts_r-medium"
_SENTENCE_GAP_S = 0.2


def _files(voice: str, model_sha256: str, config_sha256: str) -> tuple[ModelFile, ...]:
    language, name, quality = voice.split("-")
    url = f"{_HOST}/{language}/{name}/{quality}/{voice}.onnx"
    return (
        ModelFile(f"{voice}.onnx", url, model_sha256),
        ModelFile(f"{voice}.onnx.json", f"{url}.json", config_sha256),
    )


_VCTK = _files(
    _BRITISH,
    "fc3d92d266b1a6c03af2a38215e0eee430ca7fb360f641d7c3dcb17c7670c0f3",
    "8cc5a7678bf893c35cb6fde5d0812fb7e2b63e1eef54db250afd525277471f2d",
)
_LIBRITTS = _files(
    _AMERICAN,
    "10bb85e071d616fcf4071f369f1799d0491492ab3c5d552ec19fb548fac13195",
    "b471dc60d2d8335e819c393d196d6fbf792817f40051257b269878505bc9afb3",
)
_SINGLE_READERS = (
    *_files(
        "en_US-norman-medium",
        "b9739443232a80a59c7d18810dd856899bf16a7964725f5ab81ea49b1351cb71",
        "6c2db7f558a4a8deb9fe822583c1c5105f6c4e834dd0f9de8ad17a888ee9fe1d",
    ),
    *_files(
        "en_US-john-medium",
        "789c6c875726e627ddee93d51d8727859abe9c091c3d141591f4b83c2072e988",
        "af60f177b6b550f3d7a302720c0fb89e7f94a82b5dca464775ef63b1c69ba09a",
    ),
    *_files(
        "en_US-mike-medium",
        "6876866e3dfadc7f044bc5e4fbac16c47b5a1e79eaec04e3bb0c2c6e9da8a857",
        "8c6e040667a91624501e4b30c460ef389ad3c995164788c89dd9522151ecbc4c",
    ),
)
"""American men: VCTK has only four, all of them about twenty."""


class PiperEngine(CastFromCards, DownloadedEngine):
    """Runs Piper in this process through ONNX Runtime."""

    info = EngineInfo(
        id="piper",
        name="Piper",
        tier=EngineTier.LOCAL,
        summary="Much faster than listening, even on an old computer, with a large cast. "
        "Clear, but flatter and less human than Kokoro.",
        licence="Engine GPL-3.0, voices trained on recordings that are CC BY 4.0 (VCTK, Hi-Fi "
        "TTS), CC0 or in the public domain. Finished audio may be sold, with the credit that "
        "credits.txt gives.",
        # Books made with one cast may hold voices of the other, so both name everybody.
        credit="Voices of Piper, trained on the CSTR VCTK Corpus (University of Edinburgh), the "
        "Hi-Fi Multi-Speaker English TTS Dataset (NVIDIA) and, for some of the Americans, "
        "LibriTTS-R (Google). All are under CC BY 4.0, "
        "https://creativecommons.org/licenses/by/4.0/",
        homepage="https://github.com/OHF-Voice/piper1-gpl",
        capabilities=EngineCapabilities(pace=True, phonemes=True, max_chars=400),
        download_mb=268,
        hosts=("huggingface.co",),
        realtime_factor=0.065,
        tested=True,
        automatic=True,
        recommended_for="Old or weak computers, and quick drafts of a whole book.",
    )
    package = "piper_tts"
    extra = "piper"
    files = (*_VCTK, *_SINGLE_READERS)
    essential = _VCTK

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
        """The speakers that passed our listening checks, best first.

        Once the engine is installed, only those whose model is on the disk: more may have
        come with a newer version, and a recording must not stop for them.
        """
        if not language.startswith("en"):
            return []
        models = {file.path for file in self.files if file.name.endswith(".onnx")}
        if all(file.path.exists() for file in self.essential):
            models = {model for model in models if model.exists()}
        names = {model.stem for model in models}
        return [voice.card for voice in _table() if voice.card.id.split("/")[0] in names]

    def remove(self) -> None:
        """Delete the models, except those that the other cast needs as well."""
        others = PiperLargeCastEngine if type(self) is PiperEngine else PiperEngine
        others_own = [file for file in others.files if file not in self.files]
        in_use = any(file.path.exists() for file in others_own)
        self.close()
        for file in self.files:
            if not (in_use and file in others.files):
                file.path.unlink(missing_ok=True)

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
        params = request.voice.params
        model = self._load(str(params.get("voice")))
        from piper_tts import SynthesisConfig

        speaker = model.config.speaker_id_map.get(str(params.get("speaker")))
        if speaker is None and model.config.num_speakers > 1:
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
            # A voice of either cast: books made with one engine keep their voices.
            known = (*self.files, *_LIBRITTS)
            path = next((f.path for f in known if f.name == f"{voice}.onnx"), None)
            if path is None:
                raise SpeechError(f"Piper has no voice called {voice!r}.")
            if not path.exists():
                owner = PiperLargeCastEngine if voice == _AMERICAN else PiperEngine
                raise EngineUnavailableError(
                    f"The model of the voice {voice!r} is not on this computer. Download it with: "
                    f"{recitara_command(f'engines install {owner.info.id}')}"
                )
            from piper_tts import PiperConfig, PiperVoice

            config = json.loads(Path(f"{path}.json").read_text(encoding="utf-8"))
            self._models[voice] = PiperVoice(
                session=open_model(path), config=PiperConfig.from_dict(config)
            )
        return self._models[voice]


class PiperLargeCastEngine(PiperEngine):
    """The same engine with a cast whose terms deserve a thought."""

    info = PiperEngine.info.model_copy(
        update={
            "id": "piper-libritts",
            "name": "Piper, large American cast",
            "summary": "Piper with 140 more American voices. As quick, and as flat.",
            "licence": "Engine GPL-3.0, voices trained on CC BY 4.0 recordings (VCTK, LibriTTS-R). "
            "Training of the American voices began with one made of recordings for research "
            "only (Lessac): ask yourself whether that matters before you publish or sell audio "
            "made with them.",
            "download_mb": 156,
            "automatic": False,
            "recommended_for": "Books with a great many Americans, for your own ears.",
        }
    )
    files = (*_VCTK, *_LIBRITTS)
    essential = files


def _table() -> tuple[MeasuredVoice, ...]:
    return load_voices("piper")
