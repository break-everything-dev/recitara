"""The choices for one book: who reads, how, what is heard around it, and which files come out."""

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.consequences import to_do_again
from recitara.contract.projects import ProjectDetail
from recitara.contract.requests import ProjectPatch
from recitara.contract.settings import as_change, list_settings, value_of
from recitara.contract.wording.format import percent
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.changes import merged
from recitara.desktop.model.output import (
    format_choices,
    qualities,
    resolution,
    resolution_hint,
    resolutions,
    with_format,
)
from recitara.domain.settings import AudioFormat, ProductionSettings

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_USUAL = ProductionSettings()
_ABOUT = {setting.name: setting.about for setting in list_settings(_USUAL, _USUAL)}


@QmlElement
@QmlUncreatable("The page where the recording is made has one.")
class ChoicesBridge(Bridge):
    """Every change shows at once and is saved in the background.

    Only what was changed is sent, so two quick changes cannot undo each other.
    """

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._needs(book.project)

    @property
    def settings(self) -> ProductionSettings:
        """The settings as they are now."""
        project = self.book.project.value
        return project.settings if project else ProductionSettings()

    @Property("QVariantMap", notify=changed)
    def values(self) -> dict[str, Any]:
        """All of them, named as in ``ProductionSettings``."""
        return self.settings.model_dump(mode="json")

    @Property("QVariantList", constant=True)
    def readers(self) -> list[dict[str, str]]:
        """Who may read."""
        return [
            {
                "value": "full_cast",
                "text": "Full cast",
                "hint": "Every character has a voice of their own, like a radio play.",
            },
            {
                "value": "single_reader",
                "text": "Single reader",
                "hint": "The narrator reads everything, like a classic audiobook.",
            },
        ]

    @Property("QVariantList", constant=True)
    def styles(self) -> list[dict[str, str]]:
        """How they may read."""
        return [
            {
                "value": "dramatic",
                "text": "Dramatic",
                "hint": "They whisper, shout and tremble where the book says so.",
            },
            {
                "value": "plain",
                "text": "Plain",
                "hint": "Calm and even throughout. Good for falling asleep.",
            },
        ]

    @Slot(str, "QVariant")
    def choose(self, name: str, value: object) -> None:
        """Change one setting. ``soundscape.enabled`` is one inside of a group."""
        self.put({name: value})

    def put(self, values: Mapping[str, Any]) -> None:
        """Change some settings, by their names.

        Say what has to be made again because of it, and offer a way back. Nothing is recorded
        before the user asks for it.
        """
        before = {name: value_of(self.settings, name) for name in values}
        # Going through the model turns the plain values of QML into ours, and checks them.
        patch = ProductionSettings.model_validate(as_change(values))
        follows: list[str] = []

        def expect(project: ProjectDetail) -> ProjectDetail:
            return project.model_copy(update={"settings": merged(project.settings, patch)})

        def settle(known: ProjectDetail, now: ProjectDetail) -> ProjectDetail:
            follows.append(to_do_again(known.stages, now.stages, values.keys()))
            return now

        def settled(_: ProjectDetail) -> None:
            for sentence in filter(None, follows):
                self.hub.notices.tell(sentence, "Take it back", lambda: self.put(before))

        self.book.project.change(
            lambda client, _: client.update_project(self.book.id, ProjectPatch(settings=patch)),
            expect=expect,
            settle=settle,
            refused=self.hub.notices.problem,
            settled=settled,
        )

    @Slot(str, result=str)
    def about(self, name: str) -> str:
        """Return what a setting does, in the words of the setting itself."""
        return _ABOUT[name]

    @Slot(float, result=str)
    def percent(self, share: float) -> str:
        """Return "42 %", for what is under the finger right now."""
        return percent(share)

    # ---- files ----

    @Property("QVariantList", notify=changed)
    def commonFormats(self) -> list[dict[str, Any]]:  # noqa: N802
        """The kinds of file most people want."""
        return format_choices(self.settings.output, common=True)

    @Property("QVariantList", notify=changed)
    def otherFormats(self) -> list[dict[str, Any]]:  # noqa: N802
        """The others."""
        return format_choices(self.settings.output, common=False)

    @Property(bool, notify=changed)
    def usesOthers(self) -> bool:  # noqa: N802
        """Whether one of the others is chosen, so that it must not be hidden."""
        return any(choice["on"] for choice in self.otherFormats)

    @Slot(str, bool)
    def setFormat(self, name: str, on: bool) -> None:  # noqa: N802
        """Have a kind of file written, or not."""
        formats = with_format(self.settings.output, AudioFormat(name), on=on)
        self.choose("output.formats", formats)

    @Property("QVariantList", notify=changed)
    def qualities(self) -> list[dict[str, Any]]:
        """How good files that lose something can be."""
        return qualities(self.settings.output)

    @Property("QVariantList", notify=changed)
    def resolutions(self) -> list[dict[str, Any]]:
        """How finely sound can be written."""
        return resolutions(self.settings.output)

    @Property(str, notify=changed)
    def resolution(self) -> str:
        """The one that is chosen."""
        return resolution(self.settings.output)

    @Property(str, notify=changed)
    def resolutionHint(self) -> str:  # noqa: N802
        """What it counts for."""
        return resolution_hint(self.settings.output)

    @Slot(str)
    def setResolution(self, value: str) -> None:  # noqa: N802
        """Choose another resolution. Rate and depth belong together, so they go as one."""
        rate, _, depth = value.partition("/")
        self.put({"output.sample_rate": int(rate), "output.bit_depth": int(depth)})
