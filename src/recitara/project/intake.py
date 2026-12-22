"""Turns files, uploads and catalogue numbers into projects."""

import shutil
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import BinaryIO

from recitara.domain.settings import ProductionSettings
from recitara.ingest import IngestOptions
from recitara.project.adapters import CatalogueEntry
from recitara.project.errors import InvalidChangeError
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.naming import common_title, is_hidden, natural_order, safe_relative_path
from recitara.project.sources import gather, is_book_file, nothing_readable, origin_of
from recitara.project.workspace import Workspace

Fill = Callable[[Path], list[str]]
"""Puts the source files into a folder and returns the names of those it passed over."""


class Intake:
    """Creates projects."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def from_paths(self, paths: Sequence[Path], options: IngestOptions | None = None) -> Project:
        """Create a project from files or folders on this computer. They are copied."""

        def fill(source: Path) -> list[str]:
            files, passed_over = gather(paths)
            for original, relative in files:
                target = source / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, target)
            return passed_over

        return self._create(fill, options)

    def from_uploads(
        self, files: Sequence[tuple[str, BinaryIO]], options: IngestOptions | None = None
    ) -> Project:
        """Create a project from uploads, given as (relative path, content).

        In a folder, what is not a book file is passed over and noted. If nothing is left,
        that is an error, and so is a single file that is not a book.
        """

        def fill(source: Path) -> list[str]:
            passed_over = []
            for name, content in files:
                relative = safe_relative_path(name)
                if not is_book_file(relative):
                    if len(relative.parts) == 1:
                        raise nothing_readable([relative.name])
                    if not is_hidden(relative):
                        passed_over.append(relative.as_posix())
                    continue
                target = source / relative
                if target.exists():
                    raise InvalidChangeError(f"“{relative.name}” was uploaded twice.")
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as file:
                    shutil.copyfileobj(content, file)
            if not any(source.iterdir()):
                raise nothing_readable(passed_over or [name for name, _ in files])
            return passed_over

        return self._create(fill, options)

    def from_gutenberg(self, ebook_id: int, options: IngestOptions | None = None) -> Project:
        """Create a project from a Project Gutenberg book number."""

        def fill(source: Path) -> list[str]:
            self._ws.tools.download_gutenberg(ebook_id, source)
            return []

        return self._create(fill, options, ebook_id=ebook_id)

    def search_gutenberg(self, query: str) -> list[CatalogueEntry]:
        """Search the Project Gutenberg catalogue."""
        return self._ws.tools.search_gutenberg(query)

    def find_same(
        self, book: Sequence[Path] | int, options: IngestOptions | None = None
    ) -> Project | None:
        """Return the project made from exactly these files or this Gutenberg number."""
        origin = origin_of(book, options)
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
            passed_over = fill_source(source)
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
                origin=origin_of(ebook_id or top, options),
                passed_over=tuple(passed_over),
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
