"""Finds the reading rules for a language. Adding one means one module and one line here."""

from recitara.speechtext.english import ENGLISH
from recitara.speechtext.rules import Language

_LANGUAGES = {"en": ENGLISH}
_UNKNOWN = Language()


def language_for(tag: str) -> Language:
    """Return the rules for a BCP 47 tag such as 'en-GB'.

    An unknown language gets none: better to leave '12' to the speech engine, which may know
    the language, than to read it in English.
    """
    return _LANGUAGES.get(tag.replace("_", "-").split("-")[0].lower(), _UNKNOWN)
