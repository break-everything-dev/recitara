"""The settings of a book that most people never need: in groups, and what each one is called here.

What a setting does and what it takes is said once, in ``domain/settings.py``, and both interfaces
show those words (``contract.settings``). Here is only what a page needs beyond that. Every
setting is either in one of these groups or among the few big choices of the page.
"""

from collections.abc import Collection, Mapping, Sequence
from enum import StrEnum
from typing import Any, NamedTuple

from pydantic import JsonValue

from recitara.contract.settings import Setting, SettingKind
from recitara.contract.wording.format import percent
from recitara.domain.languages import NAMES, language_name, primary

_MINUS = "\N{MINUS SIGN}"
_CHECKING = "validation.enabled"

LISTENERS = ("base.en", "small.en", "tiny.en", "medium.en", "large-v3-turbo")
"""Names of listening models to suggest. Any other will do as well."""


class Control(StrEnum):
    """What a setting is chosen with in the window."""

    SWITCH = "switch"
    AMOUNT = "amount"
    """A slider."""
    LANGUAGE = "language"
    NUMBER = "number"
    NAME = "name"
    """Something to type, with suggestions."""


class Words(NamedTuple):
    """One setting: its name in the contract, and what it is called on the page."""

    name: str
    label: str
    control: Control
    step: float = 0.0
    """How far a slider goes at once."""


class Group(NamedTuple):
    """Settings that belong together."""

    group: str
    title: str
    settings: tuple[Words, ...]


GROUPS = (
    Group(
        "reading",
        "Language and variation",
        (
            Words("language", "Language of the book", Control.LANGUAGE),
            Words("variation", "Variation from line to line", Control.AMOUNT, 0.05),
            Words("seed", "Number for chance", Control.NUMBER),
        ),
    ),
    Group(
        "pauses",
        "Pauses",
        (
            Words("pauses.sentence", "Between sentences", Control.AMOUNT, 0.05),
            Words("pauses.paragraph", "Between paragraphs", Control.AMOUNT, 0.05),
            Words("pauses.speaker_change", "Before somebody answers", Control.AMOUNT, 0.05),
            Words("pauses.scene_break", "Between scenes", Control.AMOUNT, 0.1),
            Words("pauses.after_heading", "After the title of a chapter", Control.AMOUNT, 0.1),
            Words("pauses.chapter_end", "At the end of a chapter", Control.AMOUNT, 0.1),
        ),
    ),
    Group(
        "checking",
        "Checking",
        (
            Words(_CHECKING, "Compare the recording with the text", Control.SWITCH),
            Words("validation.min_match", "How strict the check is", Control.AMOUNT, 0.01),
            Words("validation.max_retries", "Record a failed line again", Control.AMOUNT, 1),
            Words("validation.recogniser", "Listening model", Control.NAME),
        ),
    ),
    Group(
        "files",
        "The finished files",
        (
            Words("output.one_file_per_chapter", "One file for each chapter", Control.SWITCH),
            Words("output.name_source", "Say where the text came from", Control.SWITCH),
            Words("output.loudness_lufs", "Loudness as a whole", Control.AMOUNT, 0.5),
            Words("output.peak_dbtp", "Loudest moment", Control.AMOUNT, 0.5),
        ),
    ),
)
"""In the order of the page."""

BIG_CHOICES = frozenset(
    {
        "cast_mode", "reading_style", "engine",
        "soundscape.enabled", "soundscape.bed_level", "soundscape.cue_level",
        "soundscape.room_acoustics",
        "output.formats", "output.sample_rate", "output.bit_depth", "output.bitrate_kbps",
    }
)  # fmt: skip
"""What the page asks before all this."""

FIELDS = (
    "name", "label", "about", "control", "value", "words",
    "least", "most", "step", "options", "usual", "back",
)  # fmt: skip


def rows_of(group: Group, settings: Mapping[str, Setting]) -> list[dict[str, Any]]:
    """Return a group as the page shows it. Without checking, there is nothing to say about how."""
    off = settings[_CHECKING].value is False
    return [
        _row(settings[words.name], words)
        for words in group.settings
        if not (off and group.group == "checking" and words.name != _CHECKING)
    ]


def _row(setting: Setting, words: Words) -> dict[str, Any]:
    named = words.control is Control.NAME
    automatic = named and setting.value == setting.default
    back = f"Back to {in_words(setting, setting.default)}"
    undoable = setting.changed and setting.kind is not SettingKind.SWITCH and not named
    return {
        "name": words.name,
        "label": words.label,
        "about": setting.about,
        "control": words.control.value,
        # A field for a name is empty while the name is chosen by itself.
        "value": "" if automatic else setting.value,
        "words": in_words(setting, setting.value),
        "least": setting.least or 0.0,
        "most": setting.most or 0.0,
        "step": words.step,
        "options": _options(words, setting),
        "usual": setting.default,
        "back": back if undoable else "",
    }


def _options(words: Words, setting: Setting) -> list[Any]:
    match words.control:
        case Control.LANGUAGE:
            return languages(str(setting.value))
        case Control.NAME:
            return list(LISTENERS)
    return []


def languages(chosen: str) -> list[dict[str, str]]:
    """Return every language to choose from by its name, and the chosen one as it is written.

    A file may say ``en-GB``. That is English, too, and must not be lost by looking at the list.
    """
    by_name = {name: code for code, name in reversed(NAMES.items())}
    here = language_name(chosen)
    if primary(chosen) != chosen or here not in by_name:
        region = f"{here} ({chosen})" if here in by_name else chosen
        by_name = {region: chosen, **by_name}
    else:
        by_name[here] = chosen
    return [{"value": by_name[name], "text": name} for name in sorted(by_name)]


def in_words(setting: Setting, value: JsonValue) -> str:
    """Return a value for people: "0.6 s", "90 %", "twice", "−19 LUFS"."""
    match value:
        case bool():
            return "on" if value else "off"
        case int() | float() if setting.unit == "times":
            return {0: "never", 1: "once", 2: "twice"}.get(int(value), f"{int(value)} times")
        case int() | float() if setting.unit == "share":
            return percent(value)
        case int() | float():
            unit = {"seconds": "s"}.get(setting.unit, setting.unit)
            return f"{round(value, 2):.10g} {unit}".rstrip().replace("-", _MINUS)
    return str(value)


def note_on(group: Group, settings: Mapping[str, Setting]) -> str:
    """Say how a group stands, for the line that opens it: whether checking is on, for instance."""
    names = {words.name for words in group.settings}
    # The language is that of the book and has no usual value, and checking is on or off.
    changed = [name for name in names - {_CHECKING, "language"} if settings[name].changed]
    parts = []
    if group.group == "reading":
        parts.append(language_name(str(settings["language"].value)))
    if _CHECKING in names:
        parts.append(in_words(settings[_CHECKING], settings[_CHECKING].value))
    if changed:
        parts.append(f"{len(changed)} changed")
    return ", ".join(parts) or "as usual"


def by_name(settings: Sequence[Setting]) -> dict[str, Setting]:
    """Return settings by their names."""
    return {setting.name: setting for setting in settings}


def in_groups(groups: Collection[Group] = GROUPS) -> set[str]:
    """Return the names of all settings in the groups."""
    return {words.name for group in groups for words in group.settings}
