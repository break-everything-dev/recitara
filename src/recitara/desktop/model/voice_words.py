"""Describes a voice in words, attribute by attribute, so each can say where it comes from."""

import re
from collections.abc import Callable
from typing import Literal, NamedTuple

from recitara.desktop.model.format import join
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender, VoiceDesign

VoiceAttribute = Literal["gender", "age", "pitch", "timbre", "pace", "energy", "accent"]
ATTRIBUTES: tuple[VoiceAttribute, ...] = (
    "gender",
    "age",
    "pitch",
    "timbre",
    "pace",
    "energy",
    "accent",
)
"""In reading order."""


class VoicePhrase(NamedTuple):
    """One attribute in words, and how we know it."""

    attribute: VoiceAttribute
    text: str
    basis: Basis


def _scale(value: float, steps: tuple[tuple[float, str], ...], beyond: str) -> str:
    """Pick the first word whose limit is not exceeded."""
    return next((word for limit, word in steps if value <= limit), beyond)


def pitch_word(value: float) -> str:
    """Say how high a voice is."""
    steps = (
        (-0.6, "very low"),
        (-0.15, "rather low"),
        (0.14, "medium pitch"),
        (0.59, "rather high"),
    )
    return _scale(value, steps, "very high")


def pace_word(value: float) -> str:
    """Say how fast somebody speaks."""
    steps = ((0.8, "slow"), (0.93, "unhurried"), (1.07, "steady pace"), (1.19, "brisk"))
    return _scale(value, steps, "quick")


def energy_word(value: float) -> str:
    """Say how much life is in a voice."""
    steps = ((0.2, "listless"), (0.4, "calm"), (0.6, "even-tempered"), (0.8, "lively"))
    return _scale(value, steps, "bursting with energy")


def gender_word(gender: Gender, age: int) -> str:
    """Say whose voice it is."""
    if gender is Gender.NEUTRAL:
        return "a child’s voice" if age < 18 else "a voice of no particular gender"
    if age < 18:
        return "a girl’s voice" if gender is Gender.FEMALE else "a boy’s voice"
    return "a woman’s voice" if gender is Gender.FEMALE else "a man’s voice"


_LANGUAGES = {
    "ar": "Arabic", "bg": "Bulgarian", "ca": "Catalan", "cs": "Czech", "cy": "Welsh",
    "da": "Danish", "de": "German", "el": "Greek", "en": "English", "es": "Spanish",
    "et": "Estonian", "fi": "Finnish", "fr": "French", "ga": "Irish", "gd": "Scottish Gaelic",
    "he": "Hebrew", "hi": "Hindi", "hr": "Croatian", "hu": "Hungarian", "is": "Icelandic",
    "it": "Italian", "ja": "Japanese", "ko": "Korean", "la": "Latin", "lt": "Lithuanian",
    "lv": "Latvian", "nb": "Norwegian", "nl": "Dutch", "no": "Norwegian", "pl": "Polish",
    "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", "sk": "Slovak", "sl": "Slovenian",
    "sr": "Serbian", "sv": "Swedish", "tr": "Turkish", "uk": "Ukrainian", "vi": "Vietnamese",
    "yi": "Yiddish", "zh": "Chinese",
}  # fmt: skip
_COUNTRIES = {
    "AT": "Austrian", "AU": "Australian", "BE": "Belgian", "BR": "Brazilian", "CA": "Canadian",
    "CH": "Swiss", "GB": "British", "IE": "Irish", "IN": "Indian", "JM": "Jamaican",
    "MX": "Mexican", "NG": "Nigerian", "NZ": "New Zealand", "PH": "Philippine",
    "PT": "European", "SG": "Singapore", "US": "American", "ZA": "South African",
}  # fmt: skip
_REGIONS = {
    ("en", "GB-SCT"): "Scottish English",
    ("en", "GB-WLS"): "Welsh English",
    ("en", "GB-NIR"): "Northern Irish English",
    ("es", "ES"): "European Spanish",
}


def accent_word(accent: str) -> str:
    """Turn "en-GB (rural)" into "British English, rural"; show anything else as it is."""
    match = re.fullmatch(r"([A-Za-z]{2,3})(?:-([\w-]+))?(?:\s*\((.+)\))?", accent.strip())
    if match is None:
        return accent
    code, region, note = match[1].lower(), (match[2] or "").upper(), match[3]
    language = _LANGUAGES.get(code)
    if language is None:
        return accent
    name = language
    if region:
        country = _COUNTRIES.get(region)
        plain = f"{country} {language}" if country else f"{language} ({match[2]})"
        name = _REGIONS.get((code, region), plain)
    return f"{name}, {note}" if note else name


ATTRIBUTE_WORDS: dict[VoiceAttribute, Callable[[VoiceDesign], str]] = {
    "gender": lambda d: gender_word(d.gender.value, d.age.value),
    "age": lambda d: f"about {d.age.value}",
    "pitch": lambda d: pitch_word(d.pitch.value),
    "timbre": lambda d: join(d.timbre.value),
    "pace": lambda d: pace_word(d.pace.value),
    "energy": lambda d: energy_word(d.energy.value),
    "accent": lambda d: accent_word(d.accent.value),
}


def basis_of(design: VoiceDesign, attribute: VoiceAttribute) -> Basis:
    """Return how we know an attribute."""
    basis: Basis = getattr(design, attribute).basis
    return basis


def describe_voice(design: VoiceDesign) -> list[VoicePhrase]:
    """Return the attributes worth mentioning, in reading order.

    What nobody stated is left out, except whose voice it is: a description has to start
    somewhere.
    """
    phrases = [
        VoicePhrase(name, ATTRIBUTE_WORDS[name](design), basis_of(design, name))
        for name in ATTRIBUTES
    ]
    return [
        phrase
        for phrase in phrases
        if phrase.text and (phrase.attribute == "gender" or phrase.basis is not Basis.DEFAULT)
    ]
