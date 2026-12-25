"""What has to come from the internet: said beforehand, fetched in one go, or done without.

A recording fetches what it lacks before anything else, so that it does not stop in the middle. What
that will be can be asked for first, and both interfaces show it. Voices are indispensable; without
the listening model a book is recorded all the same, and checked later.
"""

from collections.abc import Sequence

from recitara.contract.downloads import (
    CATALOGUE,
    LISTENING,
    SOUNDS,
    VOICES,
    Announcement,
    Download,
    megabytes,
)
from recitara.contract.errors import NotFoundError
from recitara.domain.engine import EngineInfo, EngineStatus, EngineTier
from recitara.domain.settings import ProductionSettings
from recitara.internet import is_offline
from recitara.ports import (
    EngineUnavailableError,
    NullProgress,
    Progress,
    RecitaraError,
    SoundWish,
)
from recitara.project.folder import Project
from recitara.project.production import Production
from recitara.project.stages import has_voices
from recitara.project.workspace import Workspace
from recitara.render import sound_wishes

_UNCHECKED = (
    "The lines will not be compared with the page: the listening model is not on this computer, "
    "and Recitara is set to stay offline."
)


class Downloads:
    """Use cases around everything that is fetched once and kept."""

    def __init__(self, workspace: Workspace, production: Production) -> None:
        self._ws = workspace
        self._production = production

    # --- For one book ------------------------------------------------------------------

    def for_work(
        self,
        project_id: str,
        *,
        reads: bool,
        records: bool,
        chapters: Sequence[int] | None = None,
        force: bool = False,
    ) -> Announcement:
        """Say what reading or recording a book would fetch, and what it would go without.

        Quick, because somebody waits for it: it looks at the disk and asks nobody.
        """
        project = self._ws.store.open(project_id)
        todo = self._production.todo(project_id, chapters, force=force or reads)
        if records and not todo:
            return Announcement()
        settings = project.manifest().settings
        offline = is_offline()
        found = [*self._voices(project, reads=reads, records=records)]
        notes = []
        if records and (ears := self._listening(settings)):
            found.append(ears)
            notes += [_UNCHECKED] if offline else []
        if records and (sounds := self._sounds(project, settings, todo)):
            found.append(sounds)
            notes += [_own_sounds(sounds)] if offline else []
        return Announcement(downloads=() if offline else tuple(found), notes=tuple(notes))

    def _voices(self, project: Project, *, reads: bool, records: bool) -> list[Download]:
        try:
            engine = self._ws.fitting_engine(project)
            info, status = engine.info, engine.status()
        except EngineUnavailableError:
            return []  # The work itself says why, and what to do.
        if status.fetched_when_needed:
            return [_voices_of(info, status)] if records else []
        cast = project.cast()
        castless = (
            reads or cast is None or not all(has_voices(cast, c, info.id) for c in cast.characters)
        )
        return [_readers_of(info, status)] if status.still_to_fetch and castless else []

    def _listening(self, settings: ProductionSettings) -> Download | None:
        try:
            model = self._ws.listening_model(settings)
        except RecitaraError:
            return None  # Nobody knows such a model. The work itself says so.
        return None if model is None or model.here else model

    def _sounds(
        self, project: Project, settings: ProductionSettings, todo: Sequence[int]
    ) -> Download | None:
        """Return the sounds that the chapters ask for; any, as long as one has not been read."""
        allowed = self._ws.config.load().allow_sound_download
        if not settings.soundscape.enabled or not allowed:
            return None
        scripts = [project.script(index) for index in todo]
        read = [script for script in scripts if script]
        unread = len(read) < len(scripts)
        wishes = [wish for script in read for wish in sound_wishes(script, settings)]
        sounds = self._ws.tools.sounds_to_fetch(self._ws.sounds(), None if unread else wishes)
        if sounds is None or sounds.here:
            return None
        if unread:
            name = "the background sounds that the book turns out to need"
            return sounds.model_copy(update={"name": name, "at_most": True})
        return sounds

    # --- In advance --------------------------------------------------------------------

    def in_advance(self) -> list[Download]:
        """List everything that can be fetched before it is needed, and what is here already."""
        found = [
            self._chosen_voices(),
            self._ears(),
            self._all_sounds(),
            self._ws.tools.catalogue(),
        ]
        return [download for download in found if download]

    def _chosen_voices(self) -> Download | None:
        try:
            engine = self._ws.get_engine(self._ws.config.load().engine)
            info, status = engine.info, engine.status()
        except EngineUnavailableError:
            return None
        if info.tier is EngineTier.REMOTE or not info.hosts:
            return None  # A service, or a program of the system.
        return _readers_of(info, status) if status.still_to_fetch else _voices_of(info, status)

    def _ears(self) -> Download | None:
        """Return the model for English, and that for other languages if there is such a book."""
        models = {
            model.name: model
            for language in self._languages()
            if (model := self._ws.tools.listening_model("auto", language))
        }
        missing = [model for model in models.values() if not model.here]
        counted = missing or list(models.values())
        if not counted:
            return None
        size = sum(model.size_mb for model in counted)
        return counted[0].model_copy(update={"size_mb": size})

    def _languages(self) -> list[str]:
        books = (listed.manifest for listed in self._ws.store.all())
        return sorted({"en", *(book.settings.language or "en" for book in books if book)})

    def _all_sounds(self) -> Download | None:
        return self._ws.tools.sounds_to_fetch(self._ws.sounds(), None)

    def engine_meant(self, what: str) -> str:
        """Return the engine whose voices ``what`` stands for, or ``""`` if it is no engine."""
        if what == VOICES:
            return self._ws.get_engine(self._ws.config.load().engine).info.id
        return what if what in {info.id for info in self._ws.tools.list_engines()} else ""

    def about(self, what: str) -> Download | None:
        """Say what fetching one thing means. ``None`` if nothing of that name is ever fetched."""
        if engine_id := self.engine_meant(what):
            engine = self._ws.get_engine(engine_id)
            info, status = engine.info, engine.status()
            if info.tier is EngineTier.REMOTE or not info.hosts:
                return None
            if status.still_to_fetch:
                return _readers_of(info, status)
            found = _voices_of(info, status)
            whole = found.model_copy(update={"name": f"the engine {info.name} and its voices"})
            return found if status.is_at_hand else whole
        others = {
            LISTENING: self._ears,
            SOUNDS: self._all_sounds,
            CATALOGUE: self._ws.tools.catalogue,
        }
        return others[what]() if what in others else None

    def for_sound(self, description: str, *, loop: bool) -> Download | None:
        """Say what hearing one sound would fetch. ``None`` if nothing."""
        if is_offline() or not self._ws.config.load().allow_sound_download:
            return None
        wish = SoundWish(description, loop=loop)
        found = self._ws.tools.sounds_to_fetch(self._ws.sounds(), [wish])
        return None if found is None or found.here else found

    def require(self, what: str) -> None:
        """Raise unless there is something of this name that is no engine."""
        if what not in {LISTENING, SOUNDS, CATALOGUE}:
            raise NotFoundError(
                f"There is nothing called “{what}” to download. There are: {VOICES}, "
                f"{LISTENING}, {SOUNDS}, {CATALOGUE}, and the engines that `recitara engines` "
                "lists."
            )

    def fetch(self, what: str, progress: Progress | None = None) -> None:
        """Fetch one of the things in ``in_advance`` that are no engines, unless it is here."""
        self.require(what)
        report = progress or NullProgress()
        if what == SOUNDS:
            self._ws.tools.fetch_all_sounds(report)
        elif what == CATALOGUE:
            self._ws.tools.fetch_catalogue(report)
        else:
            for language in self._languages():
                self._ws.tools.fetch_listening_model("auto", language, progress=report)

    # --- While working -----------------------------------------------------------------

    def fetch_for_recording(self, project_id: str, progress: Progress | None) -> None:
        """Fetch what a recording lacks, before the book is read. Without voices, stop here."""
        project = self._ws.store.open(project_id)
        with self._ws.engine_for(project, progress=progress or NullProgress()):
            self._ws.fetch_ears(project.manifest().settings, progress or NullProgress())


def _voices_of(info: EngineInfo, status: EngineStatus) -> Download:
    return Download(
        id=info.id,
        name=f"the voices of {info.name}",
        about="They speak the book.",
        size_mb=info.download_mb,
        hosts=info.hosts,
        here=status.available,
    )


def _readers_of(info: EngineInfo, status: EngineStatus) -> Download:
    return Download(
        id=info.id,
        name=f"{status.still_to_fetch}, for {info.name}",
        about="Each character is given one of them.",
        size_mb=status.still_to_fetch_mb,
        hosts=info.hosts[:1],
    )


def _own_sounds(sounds: Download) -> str:
    return (
        f"Recorded background sounds of {megabytes(sounds.size_mb)} are not on this computer, and "
        "Recitara is set to stay offline. It makes sounds of its own instead."
    )
