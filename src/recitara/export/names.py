"""File names that work on Windows, macOS and Linux."""

import re
import unicodedata

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]+')
_RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)
# File systems limit bytes, not characters, and some room is needed for number and suffix.
_MAX_BYTES = 150


def safe_name(title: str, fallback: str = "Untitled") -> str:
    """Turn a title into a file name stem, keeping its letters in any script."""
    name = unicodedata.normalize("NFC", title).replace(":", " -")
    name = " ".join(_FORBIDDEN.sub(" ", name).split())
    name = name.encode()[:_MAX_BYTES].decode(errors="ignore").strip(" .")
    if _RESERVED.fullmatch(name):
        name = f"_{name}"
    return name or fallback


def chapter_names(titles: list[str]) -> list[str]:
    """``01 - Title``: numbered so that any player keeps the order."""
    width = max(2, len(str(len(titles))))
    return [
        f"{number:0{width}} - {safe_name(title, f'Chapter {number}')}"
        for number, title in enumerate(titles, 1)
    ]
