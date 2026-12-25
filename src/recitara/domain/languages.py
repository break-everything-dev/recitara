"""Languages by name: for messages, for lists to choose from, and for engines told in words."""

import re

NAMES = {
    "ar": "Arabic", "bg": "Bulgarian", "ca": "Catalan", "cs": "Czech", "cy": "Welsh",
    "da": "Danish", "de": "German", "el": "Greek", "en": "English", "eo": "Esperanto",
    "es": "Spanish", "et": "Estonian", "fi": "Finnish", "fr": "French", "ga": "Irish",
    "gd": "Scottish Gaelic", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian",
    "hu": "Hungarian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", "ko": "Korean",
    "la": "Latin", "lt": "Lithuanian", "lv": "Latvian", "nb": "Norwegian", "nl": "Dutch",
    "no": "Norwegian", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "sk": "Slovak", "sl": "Slovenian", "sr": "Serbian", "sv": "Swedish", "tr": "Turkish",
    "uk": "Ukrainian", "vi": "Vietnamese", "yi": "Yiddish", "zh": "Chinese",
}  # fmt: skip
"""By code. Which of them can be read aloud depends on the speech engine."""

_CODE = re.compile(r"[a-z]{2,3}(-[a-z0-9]{2,8})*", re.IGNORECASE)


def primary(tag: str) -> str:
    """Return the language of a tag without its region: ``de`` for ``de-AT``."""
    return tag.split("-", maxsplit=1)[0].strip().lower()


def language_name(tag: str) -> str:
    """Return the English name of a language, or its code if we do not know it."""
    return NAMES.get(primary(tag), f"the language '{tag}'")


def language_tag(words: str) -> str | None:
    """Return the code for what somebody wrote: ``de`` for "German", ``en-GB`` for "en_gb".

    ``None`` if it is neither the name of a language we know nor formed like a code.
    """
    asked = words.strip()
    named = (code for code, name in NAMES.items() if name.casefold() == asked.casefold())
    if found := next(named, None):
        return found
    tag = asked.replace("_", "-")
    if not _CODE.fullmatch(tag):
        return None
    language, *rest = tag.split("-")
    return "-".join([language.lower(), *(p.upper() if len(p) == 2 else p.title() for p in rest)])
