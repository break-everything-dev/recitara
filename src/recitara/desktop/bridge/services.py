"""What the service can work with: speech engines, language models, and the user's defaults.

Settings, Make and Text all show them, so there is one of each for the whole window.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from PySide6.QtCore import QObject, Signal

from recitara.contract.downloads import Download
from recitara.contract.events import News
from recitara.contract.jobs import Job, JobKind
from recitara.contract.services import ConfigView, EngineEntry, Health, ProviderEntry
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.jobs import Jobs
from recitara.desktop.bridge.link import Link


class Services(QObject):
    """A ``Document`` for each. They are read when somebody first ``want``s them."""

    configured = Signal()
    """The service has agreed to a change of the defaults. ``config`` shows it before that, when
    asking the service what follows from it would still get the old answer."""

    def __init__(self, link: Link, jobs: Jobs, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._link = link
        self._models: dict[str, Document[list[str]]] = {}
        self.engines: Document[list[EngineEntry]] = Document(
            link, "engines", lambda c: c.engines(), self
        )
        self.providers: Document[list[ProviderEntry]] = Document(
            link, "providers", lambda c: c.providers(), self
        )
        self.config: Document[ConfigView] = Document(link, "config", lambda c: c.config(), self)
        self.downloads: Document[list[Download]] = Document(
            link, "downloads", lambda c: c.downloads(), self
        )
        self.health: Document[Health] = Document(link, "health", lambda c: c.health(), self)
        jobs.ended.connect(self._work_ended)
        link.news.connect(self._hear)

    def models(self, provider: str) -> Document[list[str]]:
        """What a provider offers right now. Asking may contact a service on the internet."""
        if provider not in self._models:
            self._models[provider] = Document(
                self._link, f"models of {provider}", lambda c: c.models(provider), self
            )
        return self._models[provider]

    def configure(
        self,
        changes: Mapping[str, object],
        *,
        keys: Mapping[str, str] | None = None,
        keys_in_file: bool = False,
        refused: Callable[[str], None],
        settled: Callable[[], None] | None = None,
    ) -> None:
        """Change some of the user's defaults, and keys. The rest stays as it is."""

        def done(_: ConfigView) -> None:
            # A key or an address makes engines and models usable, or takes them away.
            self.engines.refresh_if_wanted()
            self.providers.refresh_if_wanted()
            self.downloads.refresh_if_wanted()
            for models in self._models.values():
                models.forget()  # Whoever is on this computer is asked again by itself.
            self.configured.emit()
            if settled:
                settled()

        self.config.change(
            lambda client, _: client.update_config(changes, keys, keys_in_file=keys_in_file),
            expect=lambda config: config.model_copy(update=dict(changes)),
            settle=lambda _, answer: answer,
            refused=refused,
            settled=done,
        )

    def refresh(self) -> None:
        """Read afresh what somebody looks at: a command elsewhere may have changed it."""
        documents: tuple[Document[Any], ...]
        documents = (self.engines, self.providers, self.config, self.downloads, self.health)
        for document in documents:
            document.refresh_if_wanted()

    def _work_ended(self, job: Job) -> None:
        # Recording fetches what is missing, too.
        if job.kind in {JobKind.INSTALL_ENGINE, JobKind.DOWNLOAD, JobKind.RENDER, JobKind.MAKE}:
            self.engines.refresh_if_wanted()
            self.downloads.refresh_if_wanted()

    def _hear(self, news: News) -> None:
        if news.complete:  # Another service than before, perhaps with other programs in reach.
            self.refresh()
