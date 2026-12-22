"""Applies the user's own pronunciations."""

import re
from collections.abc import Mapping


def respell(text: str, entries: Mapping[str, str]) -> str:
    """Replace whole words by their respellings, longest first, each word only once.

    'Reading' the town leaves 'reading' the pastime alone, but a heading in capitals and a
    lower-case entry at the start of a sentence are recognised.
    """
    spoken: dict[str, str] = {}
    for written, said in entries.items():
        if written.strip():
            for form in (written[:1].upper() + written[1:], written.upper(), written):
                if form == written or form not in entries:
                    spoken[form] = said
    if not spoken:
        return text
    words = "|".join(re.escape(form) for form in sorted(spoken, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{words})(?!\w)", lambda match: spoken[match[0]], text)
