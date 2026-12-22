"""Names that are safe on every system and cannot point outside their folder."""

import re
import unicodedata
from collections.abc import Callable
from os.path import commonprefix
from pathlib import Path, PurePosixPath

from recitara.project.errors import InvalidChangeError

BOOK_EXTENSIONS = frozenset(
    {
        *(".txt", ".text", ".md", ".markdown", ".html", ".htm", ".xhtml"),
        *(".epub", ".docx", ".pdf", ".zip"),
    }
)

_MAX_SLUG = 60
_MAX_NAME = 120
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Windows refuses these as file names, with or without an extension.
_RESERVED = frozenset(
    {"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10))}
)
_FORBIDDEN = re.compile(r'[<>:"|?*\x00-\x1f\x7f]')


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


def safe_relative_path(name: str) -> Path:
    """Clean a path sent by a browser. Raises if it tries to leave its folder."""
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if not parts or parts[0] == "/" or ".." in parts or re.match(r"^[A-Za-z]:", parts[0]):
        raise InvalidChangeError(f"“{name}” is not a usable file name.")
    return Path(*(_safe_part(part) for part in parts))


def _safe_part(part: str) -> str:
    cleaned = _FORBIDDEN.sub("_", unicodedata.normalize("NFC", part)).strip().rstrip(".")
    stem, dot, extension = cleaned.rpartition(".")
    if len(cleaned) > _MAX_NAME:
        cleaned = f"{stem[: _MAX_NAME - len(extension) - 1]}{dot}{extension}"
    if not cleaned or cleaned.split(".")[0].lower() in _RESERVED:
        cleaned = f"_{cleaned}"
    return cleaned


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
