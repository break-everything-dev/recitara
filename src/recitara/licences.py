"""Finds the licence of everything this installation of Recitara is made of.

What belongs to Recitara itself is known. What was installed next to it is asked, so that the
list is right for whichever engines somebody has added.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from importlib.metadata import Distribution, PackageNotFoundError, distribution
from pathlib import Path

_HERE = Path(__file__).parent
_WINDOW = _HERE / "desktop/qml/Recitara/Ui"
"""Named here and not asked of the window, which may be missing with all of Qt."""
_CMUDICT = _HERE / "pronunciation/data/LICENSE-CMUdict.txt"
_LONGEST = 100_000
"""Somebody who wants to read more than a book of licences is better served by the file."""

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_TEXT = re.compile(r"(licen[cs]e|copying|notice)[^/]*$", re.IGNORECASE)
_GNU = {
    "LGPL-3.0": ("GNU LESSER GENERAL PUBLIC", "https://www.gnu.org/licenses/lgpl-3.0.txt"),
    "GPL-3.0": ("GNU GENERAL PUBLIC", "https://www.gnu.org/licenses/gpl-3.0.txt"),
}
"""How their texts begin, and where they are. Not everybody encloses the one they name."""
_NOTES = {
    "pyside6-essentials": "Qt for Python and Qt itself, with which this window is drawn. Recitara "
    "uses only the parts that are under the LGPL. Qt contains the work of many others: "
    "https://doc.qt.io/qt-6/licenses-used-in-qt.html",
    "pyside6-addons": "More of Qt for Python and Qt, among it what plays the sound. For that it "
    "contains libraries of FFmpeg, which are under the LGPL 2.1: https://ffmpeg.org/legal.html",
}


@dataclass(frozen=True)
class Component:
    """Something Recitara is made of."""

    name: str
    version: str
    licence: str
    use: str
    """What it does for us, if that is not a matter for programmers."""
    texts: tuple[Path, ...]
    note: str = ""

    def text(self) -> str:
        """Return the licence as its authors wrote it, or where to read it."""
        found = [_read(file) for file in self.texts]
        if not found:
            found = [
                f"This part comes without the text of its licence. Its authors name it as: "
                f"{self.licence or 'not stated'}."
            ]
        enclosed = "".join(found).upper()
        found += [
            f"{name}: {address}"
            for name, (title, address) in _GNU.items()
            if name in self.licence and title not in enclosed
        ]
        return "\n\n\n".join(part for part in (self.note, *found) if part)


def _read(file: Path) -> str:
    text = file.read_text("utf-8", errors="replace").strip()
    if len(text) <= _LONGEST:
        return text
    return f"{text[:_LONGEST]}…\n\nThis is only the beginning. All of it is in {file}"


@cache
def components() -> tuple[Component, ...]:
    """Return everything: our own parts first, then the others by name."""
    installed = sorted(_installed("recitara"), key=lambda c: c.name.casefold())
    return (*_own_parts(), *installed)


def _own_parts() -> Iterator[Component]:
    fonts = _WINDOW / "fonts"
    ours = _distribution("recitara")
    yield Component(
        "Recitara",
        ours.version if ours else "",
        "MIT",
        "This program, and whom it has to thank",
        _texts_of(ours) if ours else (),
    )
    for name, use in (
        ("Besley", "The typeface of titles"),
        ("Cabin", "The typeface of the window"),
        ("Literata", "The typeface of words from a book"),
    ):
        yield Component(name, "", "OFL-1.1", use, (fonts / f"LICENSE-{name}-OFL.txt",))
    yield Component("Lucide", "", "ISC", "The symbols", (_WINDOW / "LICENSE-Lucide-ISC.txt",))
    yield Component(
        "CMU Pronouncing Dictionary", "", "BSD-2-Clause", "How English words sound", (_CMUDICT,)
    )


def _distribution(name: str) -> Distribution | None:
    try:
        return distribution(name)
    except PackageNotFoundError:
        return None


def _installed(root: str) -> Iterator[Component]:
    """Yield what a package needs, and what that needs, as far as it is there."""
    seen, waiting = {root}, _needed_by(root, extras=True)
    while waiting:
        name = waiting.pop()
        found = None if name in seen else _distribution(name)
        seen.add(name)
        if found:
            yield _component(name, found)
            waiting += _needed_by(name)


def _needed_by(name: str, *, extras: bool = False) -> list[str]:
    """Return the names of packages. Of extras only our own count: others we do not ask for."""
    found = _distribution(name)
    names = []
    for requirement in (found.requires or []) if found else []:
        what, _, condition = requirement.partition(";")
        match = _NAME.match(what)
        if match and (extras or "extra" not in condition):
            names.append(re.sub(r"[-_.]+", "-", match[0]).lower())
    return names


def _component(key: str, found: Distribution) -> Component:
    about = found.metadata
    named = (about[field] for field in ("License-Expression", "License") if field in about)
    stated = next(filter(None, named), "")
    classes = [c for c in about.get_all("Classifier") or [] if c.startswith("License ::")]
    # Some put the whole text where its name belongs.
    if not stated or len(stated) > 80 or "\n" in stated:
        stated = classes[0].rpartition(" :: ")[2] if classes else ""
    return Component(
        name=about["Name"],
        version=found.version,
        licence=stated.strip(),
        use="",
        texts=_texts_of(found),
        note=_NOTES.get(key, ""),
    )


def _texts_of(found: Distribution) -> tuple[Path, ...]:
    files = [f for f in found.files or [] if _TEXT.search(str(f)) and f.suffix != ".py"]
    beside = [f for f in files if ".dist-info/" in f.as_posix()]
    return tuple(p for f in beside or files if (p := Path(str(f.locate()))).is_file())
