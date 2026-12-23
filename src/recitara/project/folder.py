"""One project on disk: typed access to its files."""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from recitara.casting import with_located_recordings, with_portable_recordings
from recitara.contract.errors import BrokenProjectError, InvalidChangeError, NotFoundError
from recitara.domain.book import Book, Chapter
from recitara.domain.cast import Cast
from recitara.domain.pronunciation import WordList
from recitara.domain.report import ChapterReport
from recitara.domain.script import ChapterScript
from recitara.project.files import exclusive, read_replaceable, write_atomically
from recitara.project.manifest import SCHEMA_VERSION, Manifest, RenderRecord, now
from recitara.project.stages import current_stages, included, lines_to_check

ModelT = TypeVar("ModelT", bound=BaseModel)
JsonObject = dict[str, JsonValue]
Migration = Callable[[Path, JsonObject], JsonObject]
"""Upgrades a project by one schema version. Gets the folder and the raw manifest."""

MANIFEST = "project.json"
_EDIT_WAIT_S = 20.0
_COVERS = {b"\xff\xd8\xff": "cover.jpg", b"\x89PNG\r\n\x1a\n": "cover.png"}
_json_object: TypeAdapter[JsonObject] = TypeAdapter(JsonObject)


class ModelCache:
    """Remembers parsed files until they change on disk.

    Books and scripts are read on nearly every request but rarely change, and the values
    are immutable, so sharing them is safe. Every write replaces the file, which changes
    its inode, so a stale entry cannot go unnoticed.
    """

    def __init__(self, limit: int = 512) -> None:
        self._limit = limit
        self._entries: dict[Path, tuple[tuple[int, int, int], BaseModel]] = {}

    def read(self, path: Path, model: type[ModelT]) -> ModelT:
        """Return the file parsed as ``model``. Raises ``FileNotFoundError``."""
        info = path.stat()
        stamp = (info.st_mtime_ns, info.st_size, info.st_ino)
        entry = self._entries.get(path)
        if entry is not None and entry[0] == stamp and isinstance(entry[1], model):
            return entry[1]
        value = model.model_validate_json(read_replaceable(path))
        if len(self._entries) >= self._limit:
            self._entries.clear()
        self._entries[path] = (stamp, value)
        return value


class Project:
    """A project folder. Holds no state of its own, so any number may be open at once."""

    def __init__(
        self,
        root: Path,
        *,
        cache: ModelCache | None = None,
        migrations: dict[int, Migration] | None = None,
    ) -> None:
        self.root = root
        self._cache = cache or ModelCache()
        self._migrations = migrations or {}

    # --- Places ----------------------------------------------------------------------

    @property
    def id(self) -> str:
        """The folder name, which is the project's id."""
        return self.root.name

    @property
    def source_dir(self) -> Path:
        """The files as given."""
        return self.root / "source"

    @property
    def output_dir(self) -> Path:
        """What the user takes away."""
        return self.root / "output"

    @property
    def cache_dir(self) -> Path:
        """Safe to delete at any time."""
        return self.root / "cache"

    @property
    def voices_dir(self) -> Path:
        """Reference recordings that came with an imported cast."""
        return self.root / "voices"

    @property
    def cover(self) -> Path | None:
        """The cover image, if there is one."""
        return next((p for n in _COVERS.values() if (p := self.root / n).is_file()), None)

    def audio_path(self, chapter: int) -> Path:
        """The mastered chapter. May not exist yet."""
        return self.root / "audio" / f"ch-{chapter + 1:03}.flac"

    def _script_path(self, chapter: int) -> Path:
        return self.root / "script" / f"ch-{chapter + 1:03}.json"

    # --- Locks -----------------------------------------------------------------------

    def editing(self) -> AbstractContextManager[None]:
        """Hold this around every read-change-write. Short; others wait for it."""
        return exclusive(
            self.root / ".edit.lock",
            wait_s=_EDIT_WAIT_S,
            busy="The project is being changed by another Recitara. Please try again.",
        )

    def working(self) -> AbstractContextManager[None]:
        """Hold this during a long job. Others are turned away at once."""
        return exclusive(
            self.root / ".work.lock",
            wait_s=0,
            busy=f"Another job is already working on “{self.id}”. Wait for it or cancel it.",
        )

    @contextmanager
    def changing(self) -> Iterator["Changes"]:
        """Edit the manifest and any files, then store the manifest with fresh stages."""
        with self.editing():
            changes = Changes(self, self.manifest())
            yield changes
            self.save_manifest(changes.manifest)

    # --- Reading ---------------------------------------------------------------------

    def manifest(self) -> Manifest:
        """Return ``project.json``, upgraded to the current schema if it is older."""
        try:
            raw = _json_object.validate_json(read_replaceable(self.root / MANIFEST))
            raw = self._migrated(raw)
            # The folder may have been renamed or copied by hand; its name is what counts.
            return Manifest.model_validate({**raw, "id": self.id})
        except (OSError, ValidationError) as error:
            raise BrokenProjectError(
                f"The project “{self.id}” cannot be read: {_first_line(error)}"
            ) from error

    def _migrated(self, raw: JsonObject) -> JsonObject:
        version = raw.get("schema_version")
        if not isinstance(version, int) or version > SCHEMA_VERSION:
            raise BrokenProjectError(
                f"The project “{self.id}” was made by a newer Recitara. Please update."
            )
        while version < SCHEMA_VERSION:
            step = self._migrations.get(version)
            if step is None:
                raise BrokenProjectError(f"The project “{self.id}” is too old to be opened.")
            raw = {**step(self.root, raw), "schema_version": version + 1}
            version += 1
        return raw

    def book(self) -> Book:
        """Return the book."""
        return self._read(self.root / "book.json", Book, "The book")

    def chapter(self, index: int) -> Chapter:
        """Return one chapter by index."""
        found = next((c for c in self.book().chapters if c.index == index), None)
        if found is None:
            raise NotFoundError(f"There is no chapter {index + 1}.")
        return found

    def cast(self) -> Cast | None:
        """Return the cast, or ``None`` before the analysis."""
        cast = self._read_optional(self.root / "cast.json", Cast)
        return with_located_recordings(cast, self.root) if cast else None

    def script(self, chapter: int) -> ChapterScript | None:
        """Return a chapter's script, or ``None`` before the analysis."""
        return self._read_optional(self._script_path(chapter), ChapterScript)

    def words(self) -> WordList | None:
        """Return the names and unusual words, or ``None`` if nobody has looked for them."""
        return self._read_optional(self.root / "words.json", WordList)

    def report(self, chapter: int) -> ChapterReport | None:
        """Return what the checks found, or ``None`` before the chapter is recorded."""
        return self._read_optional(
            self.root / "reports" / f"ch-{chapter + 1:03}.json", ChapterReport
        )

    def render_record(self, chapter: int) -> RenderRecord | None:
        """Return how the chapter's audio was made, or ``None`` if there is no audio."""
        path = self.audio_path(chapter)
        return (
            self._read_optional(path.with_suffix(".json"), RenderRecord) if path.exists() else None
        )

    def _read_optional(self, path: Path, model: type[ModelT]) -> ModelT | None:
        return self._read(path, model, path.name) if path.exists() else None

    def _read(self, path: Path, model: type[ModelT], what: str) -> ModelT:
        try:
            return self._cache.read(path, model)
        except (OSError, ValidationError) as error:
            relative = path.relative_to(self.root).as_posix()
            raise BrokenProjectError(
                f"{what} of “{self.id}” cannot be read ({relative}): {_first_line(error)}"
            ) from error

    # --- Writing ---------------------------------------------------------------------

    def save_manifest(self, manifest: Manifest) -> None:
        """Store the manifest, with the copied facts and the stages brought up to date."""
        book = self.book()
        indexes = [chapter.index for chapter in included(self, manifest)]
        records = [record for index in indexes if (record := self.render_record(index))]
        scripts = [script for index in indexes if (script := self.script(index))]
        fresh = manifest.model_copy(
            update={
                "title": book.metadata.title,
                "author": book.metadata.author,
                "words": book.word_count,
                "chapters": len(book.chapters),
                "duration_s": sum(record.duration_s for record in records),
                "lines_to_check": sum(lines_to_check(script) for script in scripts),
                "updated_at": now(),
                "stages": current_stages(self, manifest),
            }
        )
        self._write(self.root / MANIFEST, fresh)

    def save_book(self, book: Book) -> None:
        """Store the book."""
        self._write(self.root / "book.json", book)

    def save_cast(self, cast: Cast) -> None:
        """Store the cast."""
        self._write(self.root / "cast.json", with_portable_recordings(cast, self.root))

    def save_words(self, words: WordList) -> None:
        """Store the names and unusual words."""
        self._write(self.root / "words.json", words)

    def save_script(self, script: ChapterScript) -> None:
        """Store a script. Callers verify its coverage first; see ``scripts.checked``."""
        self._write(self._script_path(script.chapter), script)

    def save_report(self, report: ChapterReport) -> None:
        """Store what the checks found."""
        self._write(self.root / "reports" / f"ch-{report.chapter + 1:03}.json", report)

    def save_render(self, record: RenderRecord, report: ChapterReport) -> None:
        """Store what is known about a chapter's audio."""
        self.save_report(report)
        self._write(self.audio_path(report.chapter).with_suffix(".json"), record)

    def save_cover(self, image: bytes) -> None:
        """Store the cover. JPEG and PNG only, because audio tags take nothing else."""
        name = next((n for magic, n in _COVERS.items() if image.startswith(magic)), None)
        if name is None:
            raise InvalidChangeError("The cover has to be a JPEG or PNG image.")
        write_atomically(self.root / name, image)
        for other in set(_COVERS.values()) - {name}:
            (self.root / other).unlink(missing_ok=True)

    def _write(self, path: Path, value: BaseModel) -> None:
        # Indented, because people are invited to read and edit these files.
        write_atomically(path, value.model_dump_json(indent=2).encode())


class Changes:
    """A project while it is being edited."""

    def __init__(self, project: Project, manifest: Manifest) -> None:
        self.project = project
        self.manifest = manifest

    def set(self, **values: object) -> None:
        """Replace fields of the manifest."""
        self.manifest = self.manifest.model_copy(update=values)


def _first_line(error: Exception) -> str:
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        return f"{where}: {first['msg']}" if where else first["msg"]
    if isinstance(error, FileNotFoundError):
        return "the file is missing"
    return str(error).splitlines()[0]
