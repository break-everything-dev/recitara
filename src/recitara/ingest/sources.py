"""From the paths the user gave to the files to read, and the reader for each."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from recitara.ingest.archive import member, open_zip
from recitara.ingest.document import Reader
from recitara.ingest.docx import DocxReader
from recitara.ingest.epub import EpubReader
from recitara.ingest.html import HtmlReader
from recitara.ingest.markdown import MarkdownReader
from recitara.ingest.pdf import PdfReader
from recitara.ingest.plaintext import TextReader
from recitara.ports import RecitaraError

READERS: tuple[Reader, ...] = (
    TextReader(),
    MarkdownReader(),
    HtmlReader(),
    EpubReader(),
    DocxReader(),
    PdfReader(),
)
_BY_SUFFIX = {suffix: reader for reader in READERS for suffix in reader.suffixes}
_KINDLE = (".mobi", ".azw", ".azw3", ".kf8", ".prc")
_HIDDEN = re.compile(r"(^|/)(\.|__MACOSX/)")
_ART = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".css")
_IGNORED = re.compile(r"(^|/)(\.|__MACOSX/|(readme|licen[cs]e|copying|changelog)(\.|$))", re.I)


@dataclass(frozen=True)
class Source:
    """One file's name as the user would know it, and its contents."""

    name: str
    data: bytes


def natural(name: str) -> list[tuple[int, int | str]]:
    """Sort key under which ``chapter2`` comes before ``chapter10``."""
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", name)
        if part
    ]


def _wanted(name: str) -> bool:
    return not _IGNORED.search(name) and PurePosixPath(name).suffix.lower() in _BY_SUFFIX


def _missed(names: Iterable[str]) -> list[str]:
    """The files that will not be read and might have held a chapter."""
    return sorted(
        (n for n in names if not (_wanted(n) or _HIDDEN.search(n) or n.lower().endswith(_ART))),
        key=natural,
    )


def gather(paths: Sequence[Path]) -> tuple[list[Source], list[str]]:
    """Expand folders and zips; several files keep the order given.

    Also returns the names of the files inside them that are passed over.
    """
    if not paths:
        raise RecitaraError("No file was given.")
    sources: list[Source] = []
    skipped: list[str] = []
    for path in paths:
        if not path.exists():
            raise RecitaraError(f"{path.name} does not exist.")
        if path.is_dir():
            inside = {p.relative_to(path).as_posix(): p for p in path.rglob("*") if p.is_file()}
            names = sorted(filter(_wanted, inside), key=natural)
            if not names:
                raise RecitaraError(f"The folder {path.name} has no readable text files.")
            sources += [Source(name, inside[name].read_bytes()) for name in names]
            skipped += _missed(inside)
        elif path.suffix.lower() == ".zip":
            inner, passed_over = _unzip(path)
            sources += inner
            skipped += passed_over
        else:
            sources.append(Source(path.name, path.read_bytes()))
    return sources, skipped


def _unzip(path: Path) -> tuple[list[Source], list[str]]:
    with open_zip(path.read_bytes(), path.name) as archive:
        files = [name for name in archive.namelist() if not name.endswith("/")]
        names = sorted(filter(_wanted, files), key=natural)
        if not names:
            raise RecitaraError(f"{path.name} has no readable text files in it.")
        return [Source(name, member(archive, name)) for name in names], _missed(files)


def reader_for(source: Source) -> Reader:
    """Choose a reader by the suffix, or by the first bytes when the suffix says nothing."""
    suffix = PurePosixPath(source.name).suffix.lower()
    head = source.data[:2048]
    if suffix in _KINDLE or head[60:68] == b"BOOKMOBI":
        raise RecitaraError(
            f"{source.name} is a Kindle file, which Recitara cannot read. Convert it to EPUB "
            "(for example with Calibre's ebook-convert) and add that instead."
        )
    if reader := _BY_SUFFIX.get(suffix):
        return reader
    if head.startswith(b"%PDF"):
        return _BY_SUFFIX[".pdf"]
    if head.startswith(b"PK"):
        with open_zip(source.data, source.name) as archive:
            names = archive.namelist()
        if "word/document.xml" in names:
            return _BY_SUFFIX[".docx"]
        if "META-INF/container.xml" in names:
            return _BY_SUFFIX[".epub"]
    elif re.search(rb"<(!doctype html|html)\b", head, re.I):
        return _BY_SUFFIX[".html"]
    elif head.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\0" not in head:
        return _BY_SUFFIX[".txt"]
    raise RecitaraError(
        f"{source.name} is not a format Recitara can read. Use text, Markdown, HTML, EPUB, "
        "Word (.docx) or PDF."
    )
