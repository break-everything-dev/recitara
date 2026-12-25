"""Google Gemini: thirty voices that act on plain-language direction.

Direction travels apart from the text, in a style field, so it cannot end up being read.
"""

import base64
from collections.abc import Sequence

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Vocalisation
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, Timbre, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.tts.base import CastFromCards
from recitara.tts.clips import SpeechError, decode_audio
from recitara.tts.credentials import credential
from recitara.tts.direction import describe_delivery, describe_sounds, describe_voice
from recitara.tts.matching import Candidate
from recitara.tts.web import key_status, send

_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
_MODEL = "gemini-3.8-flash-tts"

_F, _M = Gender.FEMALE, Gender.MALE
# Gender is Google's; the timbre is our reading of the one-word characters it gives them.
_VOICES: tuple[tuple[str, Gender, int, tuple[Timbre, ...]], ...] = (
    ("Sulafat", _F, 40, (Timbre.WARM,)),
    ("Charon", _M, 45, (Timbre.DARK, Timbre.CRISP)),
    ("Aoede", _F, 28, (Timbre.BREATHY,)),
    ("Algieba", _M, 40, (Timbre.SMOOTH,)),
    ("Gacrux", _F, 60, (Timbre.DARK,)),
    ("Algenib", _M, 55, (Timbre.GRAVELLY,)),
    ("Kore", _F, 35, (Timbre.CRISP,)),
    ("Orus", _M, 40, (Timbre.CRISP,)),
    ("Leda", _F, 20, (Timbre.BRIGHT,)),
    ("Puck", _M, 25, (Timbre.BRIGHT,)),
    ("Vindemiatrix", _F, 50, (Timbre.SOFT,)),
    ("Enceladus", _M, 45, (Timbre.BREATHY,)),
    ("Zephyr", _F, 26, (Timbre.BRIGHT,)),
    ("Iapetus", _M, 38, (Timbre.CRISP,)),
    ("Achernar", _F, 30, (Timbre.SOFT,)),
    ("Achird", _M, 30, (Timbre.WARM,)),
    ("Despina", _F, 32, (Timbre.SMOOTH,)),
    ("Umbriel", _M, 38, (Timbre.SMOOTH, Timbre.WARM)),
    ("Callirrhoe", _F, 30, (Timbre.SMOOTH, Timbre.WARM)),
    ("Schedar", _M, 45, (Timbre.SMOOTH, Timbre.DARK)),
    ("Autonoe", _F, 30, (Timbre.BRIGHT,)),
    ("Rasalgethi", _M, 50, (Timbre.DARK,)),
    ("Erinome", _F, 34, (Timbre.CRISP,)),
    ("Alnilam", _M, 45, (Timbre.BOOMING,)),
    ("Laomedeia", _F, 26, (Timbre.BRIGHT,)),
    ("Sadaltager", _M, 55, (Timbre.WARM,)),
    ("Pulcherrima", _F, 32, (Timbre.CRISP,)),
    ("Fenrir", _M, 28, (Timbre.BRIGHT, Timbre.GRAVELLY)),
    ("Sadachbia", _M, 28, (Timbre.BRIGHT,)),
    ("Zubenelgenubi", _M, 30, (Timbre.SMOOTH,)),
)
_BURSTS = {
    Vocalisation.PANTING: "<pant>",
    Vocalisation.LAUGHING: "<laugh>",
    Vocalisation.SOBBING: "<sob>",
    Vocalisation.SIGHING: "<sigh>",
    Vocalisation.YAWNING: "<yawn>",
    Vocalisation.COUGHING: "<cough>",
}


class GeminiEngine(CastFromCards):
    """Reads aloud with Gemini's speech model."""

    info = EngineInfo(
        id="gemini",
        name="Google Gemini",
        tier=EngineTier.REMOTE,
        hosts=("generativelanguage.googleapis.com",),
        summary="Thirty voices that follow direction for character, accent and mood.",
        licence="Commercial API. Google claims no rights to the audio; check its terms "
        "before selling.",
        homepage="https://ai.google.dev/gemini-api/docs/speech-generation",
        capabilities=EngineCapabilities(
            emotion=True,
            loudness=True,
            pace=True,
            vocalisations=True,
            languages=("en", "de", "fr", "es", "it", "pt", "nl", "pl", "sv", "ja", "zh"),
            max_chars=1500,
            parallel_requests=2,
        ),
        recommended_for="A large, well-directed cast for little money.",
    )

    reads_every_script = True
    sounds_in_direction = True

    def status(self) -> EngineStatus:
        """Usable once there is a key."""
        where = "https://aistudio.google.com/apikey"
        return key_status("Gemini", _key(), "GEMINI_API_KEY", where)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The prebuilt voices. Accents come from direction, so none is listed."""
        if not self.info.capabilities.speaks(language):
            return ()
        return [
            VoiceCard(id=name, name=name, gender=gender, age=age, timbre=timbre, quality=0.9)
            for name, gender, age, timbre in _VOICES
        ]

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        # No shaping: the actor is told to be ten or eighty, and shaping would do it twice.
        return EngineVoice(
            engine=self.info.id,
            params={
                "voice": match.card.id,
                "model": _MODEL,
                "instructions": describe_voice(design),
            },
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        self._require_available()
        params = request.voice.params
        style = " ".join(
            filter(
                None,
                (
                    str(params.get("instructions", "")),
                    describe_delivery(request.delivery),
                    describe_sounds(text, request),
                ),
            )
        )
        bursts = [_BURSTS[state] for state in request.delivery.vocalisations if state in _BURSTS]
        # In the text, angle brackets are stage directions, so the book may not contain any.
        script = " ".join([*bursts, text.replace("<", " ").replace(">", " ")])
        content = {
            "type": "text",
            "text": script,
            "annotations": [{"type": "speech_metadata", "style": style}],
        }
        body = {
            "model": str(params.get("model", _MODEL)),
            "input": [{"type": "user_input", "content": [content]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": self._known_voice(request.voice)}]},
        }
        answer = send(
            self.info.name, "POST", _URL, headers={"x-goog-api-key": _key()}, json=body
        ).json()
        sounds = [
            item["data"]
            for step in answer.get("steps", [])
            for item in step.get("content", [])
            if step.get("type") == "model_output" and item.get("type") == "audio"
        ]
        if not sounds:
            raise SpeechError("Gemini answered without any audio.")
        return decode_audio(base64.b64decode(sounds[-1]), source=self.info.name)


def _key() -> str:
    return credential("gemini", "api_key", "GEMINI_API_KEY", "GOOGLE_API_KEY")
