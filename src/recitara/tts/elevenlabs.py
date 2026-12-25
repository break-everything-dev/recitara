"""ElevenLabs: voice acting as a service.

Models from version 3 on act out tags in square brackets. Older models read such tags
aloud, so they only ever get the plain text.
"""

from collections.abc import Sequence
from functools import cache
from urllib.parse import quote

from pydantic import JsonValue

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.sounds import parse, to_ipa
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import decode_audio
from recitara.tts.credentials import credential
from recitara.tts.direction import EMOTIONS
from recitara.tts.matching import Candidate
from recitara.tts.residual import shaping_for
from recitara.tts.web import key_status, send

_API = "https://api.elevenlabs.io"
_MODEL = "eleven_v4"
_ACTING_MODELS = ("eleven_v3", "eleven_v4")
_VOICE_PAGES = 5

_AGES = {"young": 24, "middle_aged": 45, "middle-aged": 45, "middle aged": 45, "old": 70}
_ACCENTS = {
    "american": "en-US", "british": "en-GB", "australian": "en-AU", "irish": "en-IE",
    "canadian": "en-CA", "indian": "en-IN", "scottish": "en-GB (Scottish)",
    "south african": "en-ZA", "new zealand": "en-NZ",
}  # fmt: skip
_CATEGORY_QUALITY = {"professional": 1.0, "premade": 0.9, "generated": 0.8, "cloned": 0.7}

_LOUDNESS_TAGS = {
    Loudness.WHISPER: "[whispers]",
    Loudness.SOFT: "[softly]",
    Loudness.LOUD: "[loudly]",
    Loudness.SHOUT: "[shouting]",
}
_STATE_TAGS = {
    Vocalisation.PANTING: "[out of breath]",
    Vocalisation.LAUGHING: "[laughing]",
    Vocalisation.SOBBING: "[crying]",
    Vocalisation.SIGHING: "[sighs]",
    Vocalisation.TREMBLING: "[trembling voice]",
    Vocalisation.YAWNING: "[yawning]",
    Vocalisation.COUGHING: "[coughs]",
    Vocalisation.HOARSE: "[hoarse voice]",
}


class ElevenLabsEngine(CastFromCards):
    """Speaks with the voices in the user's account, premade ones included."""

    info = EngineInfo(
        id="elevenlabs",
        name="ElevenLabs",
        tier=EngineTier.REMOTE,
        hosts=("api.elevenlabs.io",),
        summary="Voices that act: they whisper, sob, laugh and change mood on direction.",
        licence="Commercial API. You may sell the audio on a paid plan, not on the free one.",
        homepage="https://elevenlabs.io/docs/overview/models",
        capabilities=EngineCapabilities(
            emotion=True,
            loudness=True,
            vocalisations=True,
            phonemes=True,
            languages=("en", "de", "fr", "es", "it", "pt", "nl", "pl", "sv", "ja", "zh"),
            max_chars=1500,
            parallel_requests=2,
        ),
        recommended_for="The most expressive reading by reputation, if you are willing to pay.",
    )

    reads_every_script = True

    def status(self) -> EngineStatus:
        """Usable once there is a key."""
        where = "https://elevenlabs.io/app/developers/api-keys"
        return key_status("ElevenLabs", _key(), "ELEVENLABS_API_KEY", where)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The voices in the account, best first. They speak every supported language."""
        if not _key() or not self.info.capabilities.speaks(language):
            return ()
        return _account_voices(_key())

    def _release(self) -> None:
        """Ask for the voices again next time."""
        _account_voices.cache_clear()

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        # Livelier characters get more freedom, at the price of steadiness.
        stability = round(0.65 - 0.3 * design.energy.value, 2)
        return EngineVoice(
            engine=self.info.id,
            params={"voice": match.card.id, "model": _MODEL, "stability": stability},
            shaping=shaping_for(design, match.card, native_pace=False),
            label=match.card.name,
        )

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        """Newer models read phonetic script between slashes, one of the older ones in a tag.

        The rest take neither (they would need a pronunciation dictionary stored in the account).
        """
        model = str(request.voice.params.get("model", _MODEL))
        words = to_ipa(parse(ipa)).split()
        if model.startswith("eleven_v4"):
            return " ".join(f"/{word}/" for word in words)
        if model.startswith("eleven_flash_v2") and not model.startswith("eleven_flash_v2_5"):
            tag = '<phoneme alphabet="ipa" ph="{0}">{0}</phoneme>'
            return " ".join(tag.format(word) for word in words)
        return ""

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        self._require_available()
        params = request.voice.params
        model = str(params.get("model", _MODEL))
        acts = model.startswith(_ACTING_MODELS)
        body: dict[str, JsonValue] = {
            "text": f"{tags_for(request.delivery)} {text}".strip() if acts else text,
            "model_id": model,
            "seed": request.seed,
            "voice_settings": {
                "stability": number(params, "stability", 0.5),
                "similarity_boost": number(params, "similarity", 0.75),
            },
        }
        if not acts:  # the acting models do not take context
            body |= {"previous_text": request.previous_text, "next_text": request.next_text}
        response = send(
            self.info.name,
            "POST",
            f"{_API}/v1/text-to-speech/{quote(str(params.get('voice')), safe='')}",
            headers={"xi-api-key": _key()},
            params={"output_format": "mp3_44100_128"},
            json=body,
        )
        return decode_audio(response.content, source=self.info.name)


def tags_for(delivery: Delivery) -> str:
    """Stage directions in the notation the acting models were trained on."""
    tags = [_LOUDNESS_TAGS[delivery.loudness]] if delivery.loudness in _LOUDNESS_TAGS else []
    if delivery.emotion is not Emotion.NEUTRAL:
        very = "very " if delivery.intensity > 0.7 else ""
        tags.append(f"[{very}{EMOTIONS[delivery.emotion]}]")
    tags += [_STATE_TAGS[state] for state in delivery.vocalisations if state in _STATE_TAGS]
    return " ".join(tags)


def _key() -> str:
    return credential("elevenlabs", "api_key", "ELEVENLABS_API_KEY")


@cache
def _account_voices(key: str) -> tuple[VoiceCard, ...]:
    found: list[VoiceCard] = []
    page: dict[str, str | int] = {"page_size": 100}
    for _ in range(_VOICE_PAGES):
        answer = send(
            "ElevenLabs", "GET", f"{_API}/v2/voices", headers={"xi-api-key": key}, params=page
        ).json()
        found += [_card(entry) for entry in answer.get("voices", [])]
        if not answer.get("has_more") or not answer.get("next_page_token"):
            break
        page["next_page_token"] = answer["next_page_token"]
    return tuple(sorted(found, key=lambda card: -card.quality))


def _card(entry: dict[str, JsonValue]) -> VoiceCard:
    raw = entry.get("labels")
    labels = {k: str(v).lower() for k, v in raw.items()} if isinstance(raw, dict) else {}
    gender = labels.get("gender", "")
    return VoiceCard(
        id=str(entry["voice_id"]),
        name=str(entry.get("name", "")),
        gender=Gender(gender) if gender in ("male", "female") else Gender.NEUTRAL,
        age=_AGES.get(labels.get("age", ""), 35),
        accent=_ACCENTS.get(labels.get("accent", ""), ""),
        quality=_CATEGORY_QUALITY.get(str(entry.get("category")), 0.7),
        tags=tuple(filter(None, (labels.get("descriptive"), labels.get("use_case")))),
    )
