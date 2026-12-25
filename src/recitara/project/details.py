"""Looks at projects and changes what is printed on the cover."""

from collections.abc import Collection, Mapping
from typing import TypeVar

from pydantic import JsonValue, ValidationError

from recitara.contract.errors import InvalidChangeError
from recitara.contract.projects import ChapterInfo, ProjectDetail, ProjectSummary
from recitara.domain.base import Model
from recitara.domain.book import Omission, OmissionReason
from recitara.domain.languages import language_tag, primary
from recitara.ports import EngineUnavailableError
from recitara.project import views
from recitara.project.casts import Casts
from recitara.project.folder import Changes
from recitara.project.manifest import Manifest
from recitara.project.stages import current_stages
from recitara.project.workspace import Workspace

ModelT = TypeVar("ModelT", bound=Model)
Patch = Mapping[str, JsonValue]


class Details:
    """Projects as things to list, describe, adjust and throw away."""

    def __init__(self, workspace: Workspace, casts: Casts) -> None:
        self._ws = workspace
        self._casts = casts

    def all(self) -> list[ProjectSummary]:
        """Return a summary of every project, last changed first."""
        return [views.summary(listed) for listed in self._ws.store.all()]

    def get(self, project_id: str) -> ProjectDetail:
        """Describe a project as its files are now, even if they were edited by hand."""
        project = self._ws.store.open(project_id)
        manifest = project.manifest()
        return views.detail(project, current_stages(project, manifest), self._obstacle(manifest))

    def _obstacle(self, manifest: Manifest) -> str:
        """Say why no line of the book could be recorded, whatever is installed."""
        language = manifest.settings.language
        engine = manifest.engine or "auto"
        able = [e.id for e in self._ws.tools.list_engines() if e.capabilities.speaks(language)]
        if engine in able or (engine == "auto" and able):
            return ""
        try:
            self._ws.tools.get_engine(engine, language=language)
        except EngineUnavailableError as error:
            return str(error)
        return ""

    def chapters(self, project_id: str) -> list[ChapterInfo]:
        """Describe every chapter."""
        return views.chapters(self._ws.store.open(project_id), self._ws.can_catch_up)

    def update(
        self, project_id: str, *, metadata: Patch | None = None, settings: Patch | None = None
    ) -> ProjectDetail:
        """Change only the given fields, however deeply nested.

        A new engine gives everyone a voice there at once. The voices on the old engine are
        kept, so switching back restores them. The language of the book and that of the reading
        are one thing: changing either changes both. For another one 'auto' chooses again; an
        engine that was chosen by name stays, and ``obstacle`` tells if it cannot read it.
        """
        project = self._ws.store.open(project_id)
        with project.changing() as changes:
            old = changes.manifest.settings
            new = _patched(old, settings or {})
            if new.engine != old.engine:
                self.require_engine(new.engine)
            book = project.book()
            described = _patched(book.metadata, metadata or {})
            chosen = new.language if new.language != old.language else described.language
            if chosen not in {old.language, book.metadata.language}:
                language = {"language": _tag(chosen)}
                described = described.model_copy(update=language)
                new = new.model_copy(update=language)
            if described != book.metadata:
                project.save_book(book.model_copy(update={"metadata": described}))
            # Another language has everything recorded again, so nothing speaks for the old one.
            other = primary(new.language) != primary(old.language)
            afresh = new.engine != old.engine or (new.engine == "auto" and other)
            changes.set(settings=new)
            if afresh:
                changes.set(engine_in_use="")  # 'auto' may choose afresh
        if afresh and project.cast() is not None:
            self._voice_everyone(project_id)
        return self.get(project_id)

    def require_engine(self, engine_id: str) -> None:
        """Raise unless there is a speech engine of this name, ready or not."""
        known = [info.id for info in self._ws.tools.list_engines()]
        if engine_id != "auto" and engine_id not in known:
            raise InvalidChangeError(
                f"There is no speech engine “{engine_id}”. Choose from: auto, {', '.join(known)}."
            )

    def _voice_everyone(self, project_id: str) -> None:
        try:
            self._casts.voice_everyone(project_id)
        except EngineUnavailableError:
            # Choosing an engine before installing it is fine. The cast shows as voiceless
            # until then, and rendering says what to install.
            return

    def update_chapter(
        self,
        project_id: str,
        index: int,
        *,
        title: str | None = None,
        excluded: bool | None = None,
    ) -> ChapterInfo:
        """Rename a chapter in the player's list, or leave it out of the audiobook.

        The title is a label. The heading that is read aloud is part of the text and stays.
        """
        project = self._ws.store.open(project_id)
        chapter = project.chapter(index)
        with project.changing() as changes:
            book = project.book()
            if title is not None:
                if not title.strip():
                    raise InvalidChangeError("A chapter needs a title.")
                renamed = chapter.model_copy(update={"title": title.strip()})
                chapters = tuple(renamed if c.index == index else c for c in book.chapters)
                project.save_book(book.model_copy(update={"chapters": chapters}))
            if excluded is not None:
                _include(changes, {index}, wanted=not excluded)
        return next(c for c in self.chapters(project_id) if c.index == index)

    def include(self, project_id: str, indexes: Collection[int], *, wanted: bool) -> None:
        """Leave several chapters out of the audiobook, or take them back in, all or none."""
        project = self._ws.store.open(project_id)
        for index in indexes:
            project.chapter(index)  # Raises if there is none.
        with project.changing() as changes:
            _include(changes, indexes, wanted=wanted)

    def omissions(self, project_id: str) -> list[Omission]:
        """Return all text that will not be heard, chapters left out by the user included."""
        project = self._ws.store.open(project_id)
        excluded = project.manifest().excluded
        book = project.book()
        return [
            *book.omissions,
            *(
                Omission(
                    source=chapter.paragraphs[0].source,
                    text=chapter.text,
                    reason=OmissionReason.EXCLUDED_BY_USER,
                )
                for chapter in book.chapters
                if chapter.index in excluded and chapter.paragraphs
            ),
        ]

    def set_cover(self, project_id: str, image: bytes) -> None:
        """Store a cover image."""
        project = self._ws.store.open(project_id)
        with project.changing():
            project.save_cover(image)

    def set_pronunciations(self, project_id: str, entries: Mapping[str, str]) -> dict[str, str]:
        """Replace the list of written forms and how they are said."""
        cleaned = {k.strip(): v.strip() for k, v in entries.items() if k.strip() and v.strip()}
        with self._ws.store.open(project_id).changing() as changes:
            changes.set(pronunciations=cleaned)
        return cleaned


def _include(changes: Changes, indexes: Collection[int], *, wanted: bool) -> None:
    before = set(changes.manifest.excluded)
    left_out = before - set(indexes) if wanted else before | set(indexes)
    if len(left_out) == len(changes.project.book().chapters):
        raise InvalidChangeError("At least one chapter has to stay in.")
    changes.set(excluded=tuple(sorted(left_out)))


def _tag(language: str) -> str:
    tag = language_tag(language)
    if tag is None:
        raise InvalidChangeError(
            f"“{language}” is not a language we know. Write its English name, such as German, or "
            "its code, such as de or en-GB."
        )
    return tag


def _patched(current: ModelT, patch: Patch) -> ModelT:
    try:
        return type(current).model_validate(_merged(current.model_dump(mode="json"), patch))
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise InvalidChangeError(f"{where}: {first['msg']}") from error


def _merged(current: dict[str, JsonValue], patch: Patch) -> dict[str, JsonValue]:
    merged = dict(current)
    for key, value in patch.items():
        old = merged.get(key)
        if isinstance(old, dict) and isinstance(value, dict):
            merged[key] = _merged(old, value)
        else:
            merged[key] = value
    return merged
