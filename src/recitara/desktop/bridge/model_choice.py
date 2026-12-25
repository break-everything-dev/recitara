"""Who reads the book first, for ``parts/ModelPicker.qml``. Settings, Text and Make have one."""

from collections.abc import Callable, Mapping

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.errors import InvalidChangeError
from recitara.contract.services import Preferences, ProviderEntry
from recitara.contract.settings import list_settings, understand
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.providers import (
    has_models,
    has_own_address,
    model_names,
    readers,
    tells_its_models,
    where_the_text_goes,
    without_key,
)

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_DEFAULTS = {s.name: s for s in list_settings(Preferences(), Preferences())}
_CONTEXT = _DEFAULTS["llm_context_tokens"]


@QmlElement
@QmlUncreatable("A page with a ModelPicker makes one.")
class ModelChoice(Bridge):
    """The language models, and the one that was chosen.

    ``value`` returns the provider and the model, which is empty for the usual one. ``choose``
    hears of new ones. The page calls ``renew`` whenever the choice may have changed.
    """

    changed = Signal()

    def __init__(
        self,
        hub: Hub,
        value: Callable[[], tuple[str, str]],
        choose: Callable[[str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(hub, parent)
        self._value = value
        self._choose = choose
        self._offered: Document[list[str]] | None = None
        self._wrong = ""
        self._asked = ""
        """The provider on the internet whose models somebody wanted to see."""
        self._needs(hub.services.providers)
        self._likes(hub.services.config)

    @Slot()
    def renew(self) -> None:
        """Look again at what is chosen, and at everything else."""
        self._update()

    def _update(self) -> None:
        self._ask_for_models()
        super()._update()

    def _ask_for_models(self) -> None:
        """Find out what the chosen provider has. If it does not say, any name will do.

        Only somebody on this very computer is asked without being told to. Whoever is on the
        internet hears of us when a button is pressed, and not because a page was opened.
        """
        chosen = self._provider
        asks = chosen is not None and (tells_its_models(chosen) or self._asked == chosen.id)
        offered = self.hub.services.models(chosen.id) if chosen and asks else None
        if offered is not self._offered:
            before, self._offered = self._offered, offered
            if before:
                self._drop(before)
            if offered:
                self._likes(offered)
        elif offered is not None and not offered.wanted and chosen is not None:
            # Forgotten, because a key or an address has changed.
            if tells_its_models(chosen):
                offered.want()
            else:
                self._asked = ""

    @property
    def _provider(self) -> ProviderEntry | None:
        known = self.hub.services.providers.value or []
        return next((p for p in known if p.id == self._value()[0]), None)

    # ---- what is chosen, and what else there is ----

    @Property(str, notify=changed)
    def provider(self) -> str:
        """Id of the chosen provider, or ``none``."""
        return self._value()[0]

    @Property(str, notify=changed)
    def model(self) -> str:
        """Name of the chosen model; empty for the usual one."""
        return self._value()[1]

    @Property("QVariantList", notify=changed)
    def readers(self) -> list[dict[str, str]]:
        """Everybody who can read, for a ``Choice``."""
        known = readers(self.hub.services.providers.value or [], self._value()[0])
        return [{"value": r.id, "text": r.name, "hint": r.about} for r in known]

    @Property(str, notify=changed)
    def withoutKey(self) -> str:  # noqa: N802
        """Who else could, given a key."""
        return without_key(self.hub.services.providers.value or [])

    @Property(str, constant=True)
    def aboutModel(self) -> str:  # noqa: N802
        """What choosing a model means, in the words of the setting."""
        return _DEFAULTS["llm_model"].about

    @Property(bool, notify=changed)
    def hasModels(self) -> bool:  # noqa: N802
        """Whether there is a model to choose."""
        return self._provider is not None and has_models(self._provider)

    @Property("QStringList", notify=changed)
    def models(self) -> list[str]:
        """Names to suggest."""
        offered = self._offered.value if self._offered else None
        return model_names(self._provider, offered or []) if self._provider else []

    @Property(str, notify=changed)
    def textGoesTo(self) -> str:  # noqa: N802
        """Who gets the text of the book, as a sentence; empty if it stays on this computer."""
        return where_the_text_goes(self._provider, self._value()[1])

    @Property(str, notify=changed)
    def canBeAsked(self) -> str:  # noqa: N802
        """Whom a button may ask for the models it has; empty if there is nobody to ask."""
        chosen = self._provider
        if chosen is None or not chosen.configured or not has_models(chosen):
            return ""
        return "" if self._offered and self._offered.value else chosen.text_goes_to

    @Property(bool, notify=changed)
    def asking(self) -> bool:
        """Whether an answer to that is on its way."""
        offered = self._offered
        return offered is not None and offered.value is None and offered.problem is None

    @Property(str, notify=changed)
    def modelsProblem(self) -> str:  # noqa: N802
        """Why a provider on the internet did not tell its models, if it was asked."""
        silent = not self.hasAddress and self._offered is not None and self._offered.problem
        return str(self._offered.problem) if silent and self._offered else ""

    @Slot()
    def askForModels(self) -> None:  # noqa: N802
        """Ask a provider on the internet which models it has."""
        if self._provider is None:
            return
        if self._asked == self._provider.id and self._offered:
            self._offered.refresh()
        self._asked = self._provider.id
        self._update()

    @Property(str, notify=changed)
    def usualModel(self) -> str:  # noqa: N802
        """What is used if no model is named."""
        return self._provider.default_model if self._provider else ""

    @Property(bool, notify=changed)
    def hasAddress(self) -> bool:  # noqa: N802
        """Whether it is a server of the user's own."""
        return self._provider is not None and has_own_address(self._provider)

    @Property(str, notify=changed)
    def address(self) -> str:
        """Where that server is."""
        return self._provider.base_url if self._provider else ""

    @Property(str, notify=changed)
    def addressProblem(self) -> str:  # noqa: N802
        """Why that server did not tell its models, if it did not."""
        silent = self.hasAddress and self._offered is not None and self._offered.problem
        return str(self._offered.problem) if silent and self._offered else ""

    # ---- how much it can take in ----

    @Property(str, notify=changed)
    def context(self) -> str:
        """How many tokens the user has said that server can take in; empty for the usual."""
        config = self.hub.services.config.value
        known = config is not None and config.llm_provider == self._value()[0]
        tokens = config.llm_context_tokens if config and known else None
        return str(tokens or "")

    @Property(str, constant=True)
    def aboutContext(self) -> str:  # noqa: N802
        """What that means, in the words of the setting."""
        return _CONTEXT.about

    @Property(str, notify=changed)
    def contextProblem(self) -> str:  # noqa: N802
        """Why what was typed cannot be it."""
        return self._wrong

    @Slot(str)
    def saveContext(self, text: str) -> None:  # noqa: N802
        """Remember how much the user's own server can take in. Nothing means the usual."""
        try:
            tokens = understand(Preferences, _CONTEXT.name, text)
        except InvalidChangeError:
            self._wrong = f"“{text.strip()}” does not fit. It takes {_CONTEXT.accepts}."
        else:
            self._wrong = ""
            if str(tokens or "") != self.context:
                self._remember({_CONTEXT.name: tokens})
        self._update()

    def _remember(self, about_server: Mapping[str, object], said: str = "") -> None:
        """Keep something about the user's own server, which becomes the one for new books."""
        config = self.hub.services.config.value
        provider, model = self._value()
        changes: dict[str, object] = {"llm_provider": provider}
        if config is None or config.llm_provider != provider:
            # What was said about another one does not hold here.
            changes |= {"llm_model": model, "llm_base_url": "", "llm_context_tokens": None}
        self.hub.services.configure(
            changes | dict(about_server),
            refused=self.hub.notices.problem,
            settled=lambda: self.hub.notices.tell(said) if said else None,
        )

    # ---- what the user can do ----

    @Slot(str)
    def chooseReader(self, provider: str) -> None:  # noqa: N802
        """Let another provider read, with its usual model."""
        if provider != self._value()[0]:
            self._choose(provider, "")

    @Slot(str)
    def chooseModel(self, model: str) -> None:  # noqa: N802
        """Take another model of the same provider. Any name will do."""
        provider, before = self._value()
        if model.strip() != before:
            self._choose(provider, model.strip())

    @Slot(str)
    def saveAddress(self, address: str) -> None:  # noqa: N802
        """Remember where the user's own server is."""
        self._remember({"llm_base_url": address.strip()}, said="Address saved.")
