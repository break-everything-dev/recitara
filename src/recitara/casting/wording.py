"""Puts a design into the words a casting director would use.

Engines that accept descriptions get exactly this text, so it speaks of the voice only:
no plot, no names.
"""

import re

from recitara.casting.profile import Profile
from recitara.domain.cast import CharacterRole
from recitara.domain.voice import Gender, VoiceDesign

_NOUNS = {
    # younger than: neutral, female, male
    3: ("toddler", "toddler", "toddler"),
    13: ("child", "girl", "boy"),
    18: ("teenager", "teenage girl", "teenage boy"),
    200: ("person", "woman", "man"),
}
_AGES = ((30, "young"), (45, ""), (65, "middle-aged"), (78, "elderly"), (200, "very old"))
_ACCENTS = {
    "en-GB": "British",
    "en-US": "American",
    "en-IE": "Irish",
    "en-AU": "Australian",
    "en-IN": "Indian",
}
_OF_VOICE = re.compile(r"voice|speech|speak|tone|diction|talk|sound", re.IGNORECASE)
_LONGEST_REMARK = 90


def describe(design: VoiceDesign, profile: Profile) -> str:
    """Return one or two sentences about how a character sounds."""
    if profile.role is CharacterRole.NARRATOR and not profile.statements:
        reader = {Gender.FEMALE: ", a woman", Gender.MALE: ", a man"}.get(design.gender.value, "")
        return (
            f"A warm, clear audiobook reader{reader} of about {design.age.value}. "
            "Unhurried, natural and unobtrusive."
        )
    if profile.role is CharacterRole.GROUP:
        return (
            f"One voice for several people speaking together, {_sound(design)}. {_manner(design)}"
        )
    remark = _remark(profile)
    person = _person(design)
    return f"{person[0].upper()}{person[1:]}, {_sound(design)}. {_manner(design, remark)}"


def _person(design: VoiceDesign) -> str:
    age, gender = design.age.value, design.gender.value
    column = {Gender.NEUTRAL: 0, Gender.FEMALE: 1, Gender.MALE: 2}[gender]
    noun = next(nouns[column] for limit, nouns in _NOUNS.items() if age < limit)
    if age < 18:
        return f"{_article(noun)} {noun} of about {age}"
    adjective = next(word for limit, word in _AGES if age < limit)
    phrase = f"{adjective} {noun}".strip()
    return f"{_article(phrase)} {phrase}, about {age}"


def _sound(design: VoiceDesign) -> str:
    pitch = design.pitch.value
    words = [
        *(["very low"] if pitch <= -0.7 else ["low"] if pitch <= -0.25 else []),
        *(["very high"] if pitch >= 0.7 else ["high"] if pitch >= 0.25 else []),
        *(timbre.value for timbre in design.timbre.value),
    ]
    voice = (
        f"with {_article(words[0])} {', '.join(words)} voice" if words else "with a natural voice"
    )
    accent = _accent_name(design.accent.value)
    return f"{voice} and {_article(accent)} {accent} accent" if accent else voice


def _accent_name(tag: str) -> str:
    """Return 'Scottish' for 'en-GB (Scottish)' and 'British' for 'en-GB'."""
    language, _, note = tag.partition(" (")
    return note.rstrip(")") or _ACCENTS.get(language, language)


def _manner(design: VoiceDesign, remark: str = "") -> str:
    pace, energy = design.pace.value, design.energy.value
    speed = "slowly" if pace <= 0.92 else "quickly" if pace >= 1.1 else "at an easy pace"
    if energy <= 0.35:
        force = "with little force"
    elif energy >= 0.68:
        force = "with a lot of energy"
    else:
        force = "evenly"
    return f"Speaks {speed} and {force}{f': {remark}' if remark else ''}."


def _remark(profile: Profile) -> str:
    """Return what the book itself says about the voice, if it is short enough to quote."""
    remarks = [s.text.strip(" .;,") for s in profile.statements if _OF_VOICE.search(s.origin)]
    return "; ".join(dict.fromkeys(r for r in remarks if len(r) <= _LONGEST_REMARK))


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"
