"""Languages by name, for messages and for engines that want to be told in words."""

NAMES = {
    "bg": "Bulgarian", "ca": "Catalan", "cs": "Czech", "cy": "Welsh", "da": "Danish",
    "de": "German", "el": "Greek", "en": "English", "eo": "Esperanto", "es": "Spanish",
    "et": "Estonian", "fi": "Finnish", "fr": "French", "ga": "Irish", "hr": "Croatian",
    "hu": "Hungarian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", "ko": "Korean",
    "la": "Latin", "lt": "Lithuanian", "lv": "Latvian", "nb": "Norwegian", "nl": "Dutch",
    "no": "Norwegian", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "sk": "Slovak", "sl": "Slovenian", "sr": "Serbian", "sv": "Swedish", "tr": "Turkish",
    "uk": "Ukrainian", "zh": "Chinese",
}  # fmt: skip


def primary(tag: str) -> str:
    """Return the language of a tag without its region: ``de`` for ``de-AT``."""
    return tag.split("-", maxsplit=1)[0].strip().lower()


def language_name(tag: str) -> str:
    """Return the English name of a language, or its code if we do not know it."""
    return NAMES.get(primary(tag), f"the language '{tag}'")
