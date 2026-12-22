"""Turns files, uploads and catalogue numbers into projects."""

import hashlib
import shutil
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import BinaryIO

from recitara.domain.settings import ProductionSettings
from recitara.ingest import IngestOptions
from recitara.project.adapters import CatalogueEntry
from recitara.project.errors import InvalidChangeError, NotFoundError
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.naming import (
    BOOK_EXTENSIONS,
    common_title,
    is_hidden,
    natural_order,
    safe_relative_path,
)
from recitara.project.workspace import Workspace

Fill = Callable[[Path], None]


class Intake:
    """Creates projects."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def from_paths(self, paths: Sequence[Path], options: IngestOptions | None = None) -> Project:
        """Create a project from files or folders on this computer. They are copied."""

        def fill(source: Path) -> None:
            for original, relative in _book_files(paths):
                target = source / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, target)

        return self._create(fill, options)

    def from_uploads(
        self, files: Iterable[tuple[str, BinaryIO]], options: IngestOptions | None = None
    ) -> Project:
        """Create a project from uploads, given as (relative path, content).

        A folder may hold anything, so what is not a book file is left out. If nothing is
        left, that is an error.
        """

        def fill(source: Path) -> None:
            seen = []
            for name, content in files:
                relative = safe_relative_path(name)
                seen.append(relative.name)
                if is_hidden(relative) or relative.suffix.lower() not in BOOK_EXTENSIONS:
                    continue
                target = source / relative
                if target.exists():
                    raise InvalidChangeError(f"“{relative.name}” was uploaded twice.")
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as file:
                    shutil.copyfileobj(content, file)
            if not any(source.iterdir()):
                raise _nothing_readable(seen)

        return self._create(fill, options)

    def from_gutenberg(self, ebook_id: int, options: IngestOptions | None = None) -> Project:
        """Create a project from a Project Gutenberg book number."""

        def fill(source: Path) -> None:
            self._ws.tools.download_gutenberg(ebook_id, source)

        return self._create(fill, options, ebook_id=ebook_id)

    def search_gutenberg(self, query: str) -> list[CatalogueEntry]:
        """Search the Project Gutenberg catalogue."""
        return self._ws.tools.search_gutenberg(query)

    def find_same(
        self, book: Sequence[Path] | int, options: IngestOptions | None = None
    ) -> Project | None:
        """Return the project made from exactly these files or this Gutenberg number."""
        origin = _origin(book, options)
        for listed in self._ws.store.all():
            if listed.manifest is not None and listed.manifest.origin == origin:
                return self._ws.store.open(listed.id)
        return None

    def _create(
        self, fill_source: Fill, options: IngestOptions | None, *, ebook_id: int | None = None
    ) -> Project:
        def fill(draft: Project) -> Manifest:
            source = draft.source_dir
            source.mkdir()
            fill_source(source)
            top = sorted(source.iterdir(), key=natural_order)
            book = self._ws.tools.load_book(top, options=_with_title(options, top))
            if not book.chapters:
                raise InvalidChangeError("No text was found in this book.")
            if ebook_id and not book.metadata.source_url:
                url = f"https://www.gutenberg.org/ebooks/{ebook_id}"
                metadata = book.metadata.model_copy(update={"source_url": url})
                book = book.model_copy(update={"metadata": metadata})
            draft.save_book(book)
            self._adopt_cover(draft, top)
            return Manifest(
                id=draft.id,
                title=book.metadata.title,
                origin=_origin(ebook_id or top, options),
                settings=ProductionSettings(
                    engine=self._ws.config.load().engine, language=book.metadata.language or "en"
                ),
            )

        return self._ws.store.create(fill)

    def _adopt_cover(self, draft: Project, files: Sequence[Path]) -> None:
        if len(files) != 1 or files[0].suffix.lower() != ".epub":
            return
        image = self._ws.tools.extract_cover(files[0])
        if image is None:
            return
        try:
            draft.save_cover(image)
        except InvalidChangeError:
            return  # A GIF or SVG cover: a book without a cover is still a book.


def _with_title(options: IngestOptions | None, files: Sequence[Path]) -> IngestOptions:
    """Name a book given as loose chapter files, which has no title of its own."""
    chosen = options or IngestOptions()
    if len(files) < 2 or chosen.title:
        return chosen
    title = common_title([file.name for file in files]) or "Untitled book"
    return chosen.model_copy(update={"title": title})


def _book_files(paths: Sequence[Path]) -> list[tuple[Path, Path]]:
    """Return (file, path inside the project) for files and for everything in folders."""
    found: list[tuple[Path, Path]] = []
    for path in paths:
        if path.is_dir():
            root = path.resolve()
            found += [
                (file, Path(root.name) / file.relative_to(root))
                for file in sorted(root.rglob("*"))
                if file.is_file()
                and file.suffix.lower() in BOOK_EXTENSIONS
                and not is_hidden(file.relative_to(root))
            ]
        elif not path.exists():
            raise NotFoundError(f"There is no file {path}.")
        elif path.suffix.lower() in BOOK_EXTENSIONS:
            found.append((path, Path(path.name)))
        else:
            raise _nothing_readable([path.name])
    if not found:
        raise _nothing_readable([path.name for path in paths])
    names = [relative for _, relative in found]
    if len(set(names)) < len(names):
        raise InvalidChangeError("Two of the files have the same name. Put them in one folder.")
    return found


def _nothing_readable(names: Sequence[str]) -> InvalidChangeError:
    known = ", ".join(sorted(e.removeprefix(".") for e in BOOK_EXTENSIONS))
    what = f"“{names[0]}” is not" if len(names) == 1 else "None of these files is"
    return InvalidChangeError(f"{what} a book Recitara can read. It reads {known}.")


def _origin(book: Sequence[Path] | int, options: IngestOptions | None) -> str:
    digest = hashlib.sha256((options or IngestOptions()).model_dump_json().encode())
    if isinstance(book, int):
        digest.update(f"gutenberg:{book}".encode())
        return digest.hexdigest()
    for file, relative in sorted(_book_files(book), key=lambda pair: pair[1]):
        digest.update(relative.as_posix().encode() + b"\0")
        with file.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()
