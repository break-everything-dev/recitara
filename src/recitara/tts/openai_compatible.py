"""Any server that speaks OpenAI's speech API: our door to engines we do not support.

Kokoro-FastAPI, Speaches, LocalAI, vLLM-Omni and many others answer
``POST /v1/audio/speech``. Give the address and, if the server wants one, a key.
"""

from collections.abc import Mapping, Sequence
from functools import cache

from pydantic import JsonValue

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import decode_audio
from recitara.tts.credentials import credential
from recitara.tts.direction import describe_delivery, describe_voice
from recitara.tts.matching import Candidate
from recitara.tts.residual import shaping_for
from recitara.tts.voicedata import load_voices
from recitara.tts.web import NotOfferedError, send

_ID = "openai-compatible"


class OpenAICompatibleEngine(CastFromCards):
    """Talks to a server of the user's choice."""

    info = EngineInfo(
        id=_ID,
        name="OpenAI-compatible server",
        tier=EngineTier.REMOTE,
        summary="Any server with OpenAI's speech API, on this computer or elsewhere.",
        licence="Depends on the server and its model.",
        homepage="https://github.com/remsky/Kokoro-FastAPI",
        capabilities=EngineCapabilities(pace=True, max_chars=1000),
        recommended_for="Speech models that Recitara does not support by itself.",
    )

    def status(self) -> EngineStatus:
        """Usable once an address is known. Whether it answers shows on first use."""
        if _address():
            return EngineStatus(available=True)
        return EngineStatus(
            available=False,
            reason="No server address has been set.",
            fix="Enter the address in the settings, or set OPENAI_COMPATIBLE_BASE_URL, "
            "e.g. to http://localhost:8880/v1",
        )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """What the server lists, if it lists anything."""
        return _voices_at(_address()) if _address() else ()

    def _release(self) -> None:
        """Ask for the voices again next time."""
        _voices_at.cache_clear()

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={
                "voice": match.card.id,
                "speed": round(design.pace.value, 3),
                "instructions": describe_voice(design),
            },
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        self._require_available()
        params = request.voice.params
        wishes = [str(params.get("instructions", "")), describe_delivery(request.delivery)]
        speed = number(params, "speed", 1.0) * request.delivery.pace
        body: dict[str, JsonValue] = {
            "model": credential(_ID, "model", "OPENAI_COMPATIBLE_MODEL") or "tts-1",
            "input": text,
            "voice": str(params.get("voice", "")),
            "speed": round(min(4.0, max(0.25, speed)), 3),
            "response_format": "wav",
            "instructions": " ".join(filter(None, wishes)),
        }
        url = f"{_address()}/audio/speech"
        response = send(self.info.name, "POST", url, headers=_headers(), json=body)
        return decode_audio(response.content, source=self.info.name)


def _address() -> str:
    return credential(_ID, "base_url", "OPENAI_COMPATIBLE_BASE_URL").rstrip("/")


def _headers() -> dict[str, str]:
    key = credential(_ID, "api_key", "OPENAI_COMPATIBLE_API_KEY")
    return {"Authorization": f"Bearer {key}"} if key else {}


@cache
def _voices_at(address: str) -> tuple[VoiceCard, ...]:
    url = f"{address}/audio/voices"
    try:
        answer = send("The speech server", "GET", url, headers=_headers()).json()
    except NotOfferedError:
        # Listing voices is an extension that many servers lack. Every one knows "alloy".
        answer = ["alloy"]
    listed = (answer.get("voices") or answer.get("data")) if isinstance(answer, dict) else answer
    names = [
        entry.get("id") or entry.get("name") if isinstance(entry, dict) else entry
        for entry in listed or []
    ]
    return tuple(_card(str(name)) for name in names if name)


def _card(name: str) -> VoiceCard:
    """Describe a voice by its name. Kokoro's are common on such servers, and measured."""
    known: Mapping[str, VoiceCard] = {v.card.id: v.card for v in load_voices("kokoro")}
    return known.get(name) or VoiceCard(id=name, name=name, gender=Gender.NEUTRAL, age=35)
