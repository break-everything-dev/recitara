"""Chatterbox Turbo by Resemble AI: copies a voice and really laughs, sighs and gasps.

Its makers retired it in 2026, so expect no fixes. It stays useful for the sounds no other
local engine makes. Everything it says carries an inaudible watermark ("PerTh").
"""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import Progress, SpeechRequest
from recitara.tts.base import CastFromCards
from recitara.tts.matching import Candidate
from recitara.tts.references import (
    fetch_references,
    missing_mb,
    reference_clip,
    reference_voices,
)
from recitara.tts.residual import shaping_for
from recitara.tts.worker.engine import IsolatedEngine
from recitara.tts.worker.environment import PrivateEnvironment

# The complete set of emotion and sound tags the model was trained with. Anything else in
# brackets would be read aloud.
_EMOTION_TAGS = {
    Emotion.HAPPY: "[happy]",
    Emotion.AMUSED: "[chuckle]",
    Emotion.SAD: "[crying]",
    Emotion.ANGRY: "[angry]",
    Emotion.AFRAID: "[fear]",
    Emotion.SURPRISED: "[surprised]",
    Emotion.SARCASTIC: "[sarcastic]",
}
_SOUND_TAGS = {
    Vocalisation.LAUGHING: "[laugh]",
    Vocalisation.SIGHING: "[sigh]",
    Vocalisation.COUGHING: "[cough]",
    Vocalisation.SOBBING: "[crying]",
    Vocalisation.PANTING: "[gasp]",
}


class ChatterboxEngine(CastFromCards, IsolatedEngine):
    """Drives ``worker/guests/chatterbox.py``."""

    info = EngineInfo(
        id="chatterbox",
        name="Chatterbox Turbo",
        tier=EngineTier.LOCAL,
        summary="Expressive copies of real readers, with audible laughs, sighs and gasps. "
        "Adds an inaudible watermark. No longer maintained by its makers.",
        licence="MIT; reference recordings CC BY 4.0 (VCTK). Finished audio may be sold, with the "
        "credit that credits.txt gives.",
        credit="Voices modelled on recordings of the CSTR VCTK Corpus (University of Edinburgh), "
        "under CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
        homepage="https://github.com/resemble-ai/chatterbox",
        capabilities=EngineCapabilities(
            voice_cloning=True,
            emotion=True,
            loudness=True,  # it really whispers, but does not shout
            vocalisations=True,
            max_chars=300,
        ),
        needs_gpu=True,
        download_mb=4600,
        hosts=("huggingface.co", "pypi.org", "download.pytorch.org"),
        realtime_factor=10,
        tested=True,
        recommended_for="Dramatic books on a graphics card with 4 GB of memory or more.",
    )
    # Its watermarking package needs pkg_resources, which newer setuptools no longer have.
    environment = PrivateEnvironment(
        "chatterbox", builds=("cu124",), before=("chatterbox-tts==0.1.7", "setuptools<81")
    )

    def status(self) -> EngineStatus:
        """Ready without the recordings, too: a book that is cast already does not need them."""
        status = super().status()
        if not status.available or not (missing := missing_mb()):
            return status
        what = "the recordings of the readers it imitates"
        return status.model_copy(update={"still_to_fetch": what, "still_to_fetch_mb": missing})

    def install(self, progress: Progress) -> None:
        """Bring along whom it can imitate, so that casting never has to wait for the network."""
        super().install(progress)
        fetch_references(progress)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The readers whose recordings it can copy."""
        return reference_voices() if language.startswith("en") else []

    def _parts(self, voice: EngineVoice) -> dict[str, float]:
        clip = Path(str(voice.params.get("reference_audio")))
        return {clip.stem.removeprefix("vctk-"): 1.0}

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={"reference_audio": str(reference_clip(match.card.id))},
            shaping=shaping_for(design, match.card, native_pace=False),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        return self._ask(
            "speak",
            {
                "text": f"{tags_for(request.delivery)} {text}".strip(),
                "reference_audio": str(request.voice.params.get("reference_audio")),
                "seed": request.seed,
            },
        )


def tags_for(delivery: Delivery) -> str:
    """The tags to put in front of a line; they are performed, not read."""
    tags = [_SOUND_TAGS[state] for state in delivery.vocalisations if state in _SOUND_TAGS]
    if delivery.loudness is Loudness.WHISPER:
        tags.insert(0, "[whispering]")
    elif emotion := _EMOTION_TAGS.get(delivery.emotion):
        tags.insert(0, emotion)
    return " ".join(dict.fromkeys(tags))
