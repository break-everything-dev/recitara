"""The settings the service remembers: what new books start with, keys, and sounds."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.services import NO_MODEL, ConfigView
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.engine_choice import EngineChoice
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.model_choice import ModelChoice
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.engines import AUTOMATIC
from recitara.desktop.model.settings import describe_keys

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = ("key", "name", "saved", "use", "page")


@QmlElement
@QmlUncreatable("The settings have one.")
class DefaultsBridge(Bridge):
    """Everything here is kept by the service, so the command line goes by it, too."""

    changed = Signal()
    keySaved = Signal(str)  # noqa: N815 -- QML hears it as onKeySaved
    """A key has arrived, so the field it was typed into can be emptied."""

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._keys = Rows(_FIELDS, key="key", parent=self)
        self._agreed_to_file = False
        self._engine = EngineChoice(hub, lambda: self._value.engine, self._set_engine, parent=self)
        self._model = ModelChoice(
            hub, lambda: (self._value.llm_provider, self._value.llm_model), self._set_model, self
        )
        self._needs(hub.services.config)
        self._likes(hub.services.engines, hub.services.providers)

    @property
    def _value(self) -> ConfigView:
        config = self.hub.services.config.value
        return config or ConfigView(engine=AUTOMATIC, llm_provider=NO_MODEL, keys={})

    def _update(self) -> None:
        services = self.hub.services
        known = describe_keys(
            self._value.keys, services.engines.value or [], services.providers.value or []
        )
        self._keys.show([k._asdict() for k in known])
        self._engine.renew()
        self._model.renew()
        super()._update()

    def _save(self, changes: Mapping[str, object]) -> None:
        self.hub.services.configure(changes, refused=self.hub.notices.problem)

    # ---- what new books start with ----

    @Property(EngineChoice, constant=True)
    def engine(self) -> Bridge:
        """The speech engine."""
        return self._engine

    @Property(ModelChoice, constant=True)
    def model(self) -> Bridge:
        """Who reads a book first."""
        return self._model

    def _set_engine(self, engine: str) -> None:
        self._save({"engine": engine})

    def _set_model(self, provider: str, model: str) -> None:
        changes: dict[str, Any] = {"llm_provider": provider, "llm_model": model}
        if provider != self._value.llm_provider:
            # Both belong to the provider they were entered for.
            changes |= {"llm_base_url": "", "llm_context_tokens": None}
        self._save(changes)

    # ---- keys: they go in and never come out ----

    @Property(QObject, constant=True)
    def keys(self) -> QObject:
        """Every key we could use: ``key``, ``name``, ``saved``, ``use``, ``page``."""
        return self._keys

    @Property(str, notify=changed)
    def keyStore(self) -> str:  # noqa: N802
        """What keeps the keys, e.g. "the Keychain of macOS"; empty if only a file could."""
        return self._value.key_store

    @Property(str, notify=changed)
    def keysToMove(self) -> str:  # noqa: N802
        """The services whose keys still wait in a file for the store to be unlocked."""
        names = {row["key"]: row["name"] for row in self._keys.rows}
        return ", ".join(names.get(key, key) for key in self._value.keys_to_move)

    @Property(bool, notify=changed)
    def keysInFile(self) -> bool:  # noqa: N802
        """Whether the user agreed to a file, now or by a key that lies there already."""
        return self._agreed_to_file or (
            self.keyStore == "" and any(row["saved"] for row in self._keys.rows)
        )

    @Slot(bool)
    def agreeToFile(self, agreed: bool) -> None:  # noqa: N802
        """Take a yes, or take it back. Nothing is written yet."""
        self._agreed_to_file = agreed
        self.changed.emit()

    @Slot(str, str)
    def saveKey(self, key: str, secret: str) -> None:  # noqa: N802
        """Hand a key to the service. The window keeps no copy."""
        name = self._name(key)

        def arrived() -> None:
            self.hub.notices.tell(f"The key for {name} is saved.")
            self.keySaved.emit(key)

        self.hub.services.configure(
            {},
            keys={key: secret.strip()},
            keys_in_file=self.keysInFile,
            refused=self.hub.notices.problem,
            settled=arrived,
        )

    @Slot(str)
    def forgetKey(self, key: str) -> None:  # noqa: N802
        """Delete a key. The page has asked before."""
        name = self._name(key)

        def gone() -> None:
            if self._value.keys.get(key):
                self.hub.notices.tell(
                    f"The saved key for {name} is gone. Recitara still finds one in the "
                    "environment variables of this computer."
                )
            else:
                self.hub.notices.tell(f"The key for {name} is gone.")

        self.hub.services.configure(
            {}, keys={key: ""}, refused=self.hub.notices.problem, settled=gone
        )

    def _name(self, key: str) -> str:
        return next((str(row["name"]) for row in self._keys.rows if row["key"] == key), key)

    # ---- sounds ----

    @Property(str, notify=changed)
    def soundFolder(self) -> str:  # noqa: N802
        """Where the user keeps sounds of their own."""
        return self._value.sound_folder

    @Slot(str)
    def saveSoundFolder(self, folder: str) -> None:  # noqa: N802
        """Look for sounds in another folder: a path, or an address from a dialog."""
        address = QUrl(folder)
        path = address.toLocalFile() if address.isLocalFile() else folder.strip()
        # Written as this system writes it: Qt has forward slashes everywhere.
        self._save({"sound_folder": str(Path(path)) if path else ""})

    @Property(bool, notify=changed)
    def fetchSounds(self) -> bool:  # noqa: N802
        """Whether recordings may come from the internet."""
        return self._value.allow_sound_download

    @Slot(bool)
    def setFetchSounds(self, fetch: bool) -> None:  # noqa: N802
        """Allow that, or not."""
        self._save({"allow_sound_download": fetch})
