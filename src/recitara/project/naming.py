"""Names that are safe on every system and cannot point outside their folder."""

import re
import unicodedata
from collections.abc import Callable
from os.path import commonprefix
from pathlib import Path

BOOK_EXTENSIONS = frozenset(
    {
        *(".txt", ".text", ".md", ".markdown", ".html", ".htm", ".xhtml"),
        *(".epub", ".docx", ".pdf", ".zip"),
    }
)

_MAX_SLUG = 60
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Windows refuses these as file names, with or without an extension.
_RESERVED = frozenset(
    {"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10))}
)


def slugify(title: str) -> str:
    """Turn a title into a folder name: lower-case ASCII letters, digits and hyphens."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]+", plain.lower().replace("'", ""))
    slug = "-".join(words)[:_MAX_SLUG].strip("-")
    if not slug or slug in _RESERVED:
        return f"book-{slug}".strip("-")
    return slug


def is_slug(text: str) -> bool:
    """Tell whether ``text`` could have come from ``slugify``. Anything else is refused."""
    return _SLUG.fullmatch(text) is not None and text not in _RESERVED


def first_free(slug: str, taken: Callable[[str], bool]) -> str:
    """Return ``slug``, or ``slug-2``, ``slug-3``, … whichever is free."""
    candidate, number = slug, 1
    while taken(candidate):
        number += 1
        candidate = f"{slug}-{number}"
    return candidate


def natural_order(path: Path) -> list[tuple[int, int | str]]:
    """Sort key that puts ``chapter 2`` before ``chapter 10``."""
    parts = re.split(r"(\d+)", path.as_posix().casefold())
    return [(0, int(part)) if part.isdecimal() else (1, part) for part in parts if part]


def common_title(names: list[str]) -> str:
    """Guess what several chapter files are called together: 'emma 01', 'emma 02' -> 'emma'."""
    start = commonprefix([Path(name).stem for name in names])  # noqa: RUF071 - letters, not folders
    return re.sub(r"[\W\d_]+$", "", start).replace("_", " ").strip()


def is_hidden(path: Path) -> bool:
    """Tell whether a path is clutter such as ``.DS_Store`` or ``__MACOSX/…``."""
    return any(part.startswith((".", "__MACOSX")) for part in path.parts)
