"""Everything about a book that can be chosen beyond the few big choices of the Make page."""

import random
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.errors import InvalidChangeError
from recitara.contract.services import NO_MODEL, ConfigView
from recitara.contract.settings import (
    Setting,
    book_defaults,
    list_settings,
    understand,
    value_of,
)
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.choices import ChoicesBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import book_settings as says
from recitara.domain.settings import ProductionSettings

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The page where the recording is made has one.")
class BookSettingsBridge(Bridge):
    """Settings in groups, each with its words from the contract and a way back to the usual.

    What is chosen goes through ``ChoicesBridge``, which also says what that puts out of date.
    """

    changed = Signal()

    def __init__(
        self, hub: Hub, book: OpenBook, choices: ChoicesBridge, parent: QObject | None = None
    ) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._choices = choices
        self._wrong: dict[str, str] = {}
        self._rows = {
            group.group: Rows((*says.FIELDS, "error"), key="name", parent=self)
            for group in says.GROUPS
        }
        self._needs(book.project)
        self._likes(hub.services.config)  # The usual engine is among the defaults.

    def _update(self) -> None:
        settings = self._settings
        for group in says.GROUPS:
            rows = says.rows_of(group, settings)
            self._rows[group.group].show(
                [{**row, "error": self._wrong.get(row["name"], "")} for row in rows]
            )
        super()._update()

    @property
    def _settings(self) -> dict[str, Setting]:
        return says.by_name(list_settings(self._choices.settings, self._defaults))

    @property
    def _defaults(self) -> ProductionSettings:
        project = self.book.project.value
        config = self.hub.services.config.value or ConfigView(llm_provider=NO_MODEL, keys={})
        return book_defaults(project.metadata, config) if project else ProductionSettings()

    @Property("QVariantList", constant=True)
    def groups(self) -> list[dict[str, Any]]:
        """The groups: ``group``, ``title``, and ``rows`` with ``says.FIELDS`` and ``error``."""
        return [
            {"group": group.group, "title": group.title, "rows": self._rows[group.group]}
            for group in says.GROUPS
        ]

    @Property("QVariantMap", notify=changed)
    def notes(self) -> dict[str, str]:
        """How each group stands, in a few words."""
        settings = self._settings
        return {group.group: says.note_on(group, settings) for group in says.GROUPS}

    @Slot(str, float, result=str)
    def inWords(self, name: str, value: float) -> str:  # noqa: N802
        """Return an amount for people, for what is under the finger right now."""
        return says.in_words(self._settings[name], value)

    # ---- what the user can do ----

    @Slot(str, "QVariant")
    def choose(self, name: str, value: Any) -> None:
        """Change one setting."""
        if isinstance(value, float):
            value = round(value, 4)  # A slider adds up steps, and 0.6 becomes 0.6000000001.
        self._put(name, value)

    @Slot(str, str)
    def enter(self, name: str, text: str) -> None:
        """Take what was typed for a setting, or say what would fit. Nothing means the usual."""
        if not text.strip():
            self._put(name, value_of(self._defaults, name))
            return
        try:
            value = understand(ProductionSettings, name, text)
        except InvalidChangeError:
            self._wrong[name] = f"“{text.strip()}” does not fit. It takes "
            self._wrong[name] += f"{self._settings[name].accepts}."
            self._update()
        else:
            self._put(name, value)

    @Slot(str)
    def reset(self, name: str) -> None:
        """Go back to the usual value."""
        self._put(name, value_of(self._defaults, name))

    @Slot(str)
    def draw(self, name: str) -> None:
        """Let chance choose a number: another one reads the book in another way."""
        self._put(name, random.randrange(1, 10_000))

    def _put(self, name: str, value: Any) -> None:
        if self._wrong.pop(name, None):
            self._update()
        if value != value_of(self._choices.settings, name):
            self._choices.put({name: value})
