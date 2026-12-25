"""Says in plain words what a casting director or a director would say.

For engines that take instructions in English. The words come from our closed vocabularies. Of
the book only single names go in here, with how they are said.
"""

from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.languages import NAMES
from recitara.domain.voice import Gender, Timbre, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import parse

_PERSON = {Gender.FEMALE: "woman", Gender.MALE: "man", Gender.NEUTRAL: "person"}
_CHILD = {Gender.FEMALE: "girl", Gender.MALE: "boy", Gender.NEUTRAL: "child"}

_REGIONS = {
    "GB": "British", "US": "American", "IE": "Irish", "AU": "Australian", "CA": "Canadian",
    "NZ": "New Zealand", "ZA": "South African", "IN": "Indian",
}  # fmt: skip

EMOTIONS = {
    Emotion.HAPPY: "happy",
    Emotion.SAD: "sad",
    Emotion.ANGRY: "angry",
    Emotion.AFRAID: "frightened",
    Emotion.SURPRISED: "surprised",
    Emotion.DISGUSTED: "disgusted",
    Emotion.TENDER: "tender",
    Emotion.AMUSED: "amused",
    Emotion.SOLEMN: "solemn",
    Emotion.TENSE: "tense",
    Emotion.PLEADING: "pleading",
    Emotion.SARCASTIC: "sarcastic",
}
_LOUDNESS = {
    Loudness.WHISPER: "in a whisper",
    Loudness.SOFT: "softly",
    Loudness.LOUD: "in a loud voice",
    Loudness.SHOUT: "shouting",
}
_STATES = {
    Vocalisation.PANTING: "out of breath",
    Vocalisation.LAUGHING: "laughing",
    Vocalisation.SOBBING: "sobbing",
    Vocalisation.SIGHING: "with a sigh",
    Vocalisation.TREMBLING: "with a trembling voice",
    Vocalisation.YAWNING: "yawning",
    Vocalisation.COUGHING: "coughing",
    Vocalisation.HOARSE: "hoarsely",
    Vocalisation.MUFFLED: "muffled, as if through cloth",
}


def describe_sounds(text: str, request: SpeechRequest) -> str:
    """Say how the unusual words in ``text`` sound: ``Pronounce “Siobhán” as shih-VAWN (…).``"""
    known = {
        request.text[said.start : said.end]: said.ipa
        for said in request.sounds
        if said.ipa and not said.on_purpose
    }
    notes = [
        f"“{word}” as {respelling(parse(ipa))} (/{ipa}/)"
        for word, ipa in known.items()
        if word in text
    ]
    return f"Pronounce {', '.join(notes)}." if notes else ""


def describe_voice(design: VoiceDesign) -> str:
    """Describe who is speaking: ``A man of 63 with a low, gravelly voice, …``."""
    age = design.age.value
    who = (_CHILD if age < 16 else _PERSON)[design.gender.value]
    qualities = [
        *_scaled(design.pitch.value, 0.25, "low", "high"),
        *(Timbre(timbre).value for timbre in design.timbre.value),
    ]
    voice = f"{_listed(qualities)} voice" if qualities else "natural voice"
    manner = [
        *_scaled(design.pace.value - 1, 0.07, "speaks slowly", "speaks quickly"),
        *_scaled(design.energy.value - 0.5, 0.2, "calm and restrained", "lively and energetic"),
    ]
    sentences = [
        f"A {who} of {age} with a {voice}",
        *([accent] if (accent := describe_accent(design.accent.value)) else []),
        *manner,
    ]
    return f"{', '.join(sentences)}. {design.description}".strip()


def describe_accent(accent: str) -> str:
    """Name an accent given as ``en-GB (Scottish)``; empty if there is nothing to say."""
    tag, _, note = accent.partition("(")
    language, _, region = tag.strip().partition("-")
    name = note.strip(" )") or _REGIONS.get(region.upper(), "") or _foreigner(language)
    return f"{name} accent" if name else ""


def _foreigner(language: str) -> str:
    return "" if language in ("", "en") else NAMES.get(language, "")


def describe_delivery(delivery: Delivery) -> str:
    """Describe how a line is said: ``Very angry, shouting, quickly.``; may be empty."""
    parts = []
    if emotion := EMOTIONS.get(delivery.emotion):
        parts.append(f"{_degree(delivery.intensity)}{emotion}")
    if loudness := _LOUDNESS.get(delivery.loudness):
        parts.append(loudness)
    parts += [_STATES[state] for state in delivery.vocalisations]
    parts += _scaled(delivery.pace - 1, 0.07, "slowly", "quickly")
    words = ", ".join(parts)
    sentence = f"{words[:1].upper()}{words[1:]}." if words else ""
    return f"{sentence} {delivery.note}".strip()


def _degree(intensity: float) -> str:
    return "slightly " if intensity < 0.35 else "very " if intensity > 0.7 else ""


def _scaled(value: float, threshold: float, below: str, above: str) -> list[str]:
    if abs(value) < threshold:
        return []
    return [above if value > 0 else below]


def _listed(words: list[str]) -> str:
    return ", ".join(words[:-1]) + (" and " if len(words) > 1 else "") + words[-1]
