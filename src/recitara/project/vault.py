"""Where keys are kept: in the credential store of the system, which guards passwords already.

That is the keyring of the desktop on Linux (KWallet, GNOME Keyring, KeePassXC: whatever answers
to the Secret Service), the Keychain on macOS and the Credential Manager on Windows. We name these
ourselves instead of letting the library look around: it would also take one that writes plain text.
"""

import logging
import os
import sys
import threading
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any, Protocol, TypeVar

from platformdirs import user_data_path

from recitara.ports import RecitaraError

SWITCH = "RECITARA_KEY_STORE"
"""Set to ``off``, it keeps us from the credential store."""
_STORES = {
    "darwin": ("keyring.backends.macOS", "Keyring", "the Keychain of macOS"),
    "win32": ("keyring.backends.Windows", "WinVaultKeyring", "the Credential Manager of Windows"),
}
_LINUX = ("keyring.backends.SecretService", "Keyring", "the keyring of your desktop")
_PATIENCE_S = 90.0
"""How long somebody may take to unlock it. Without a desktop nobody ever will."""

T = TypeVar("T")
log = logging.getLogger(__name__)


class KeyStoreError(RecitaraError):
    """The credential store is there but did not do what it was asked."""


class KeyVault(Protocol):
    """Something that keeps secrets. Never logs one."""

    name: str
    """What to call it in a sentence."""

    def wake(self) -> None:
        """Wait until it answers. A locked one asks its owner to unlock it."""
        ...

    def get(self, key: str) -> str:
        """Return a secret, or ``""``."""
        ...

    def put(self, key: str, secret: str) -> None:
        """Keep a secret, in place of an older one."""
        ...

    def drop(self, key: str) -> None:
        """Forget a secret. It need not be there."""
        ...


class SystemVault:
    """The credential store of the system, asked with patience but not for ever."""

    def __init__(self, backend: Any, name: str, service: str) -> None:
        self._backend = backend
        self._service = service
        self.name = name

    def wake(self) -> None:
        """Wait until it answers. A locked one asks its owner to unlock it."""
        self._ask(lambda: self._backend.get_password(self._service, "nothing"))

    def get(self, key: str) -> str:
        """Return a secret, or ``""``."""
        return self._ask(lambda: self._backend.get_password(self._service, key)) or ""

    def put(self, key: str, secret: str) -> None:
        """Keep a secret, in place of an older one."""
        self._ask(lambda: self._backend.set_password(self._service, key, secret))

    def drop(self, key: str) -> None:
        """Forget a secret. It need not be there."""
        from keyring.errors import PasswordDeleteError

        def forget() -> None:
            try:
                self._backend.delete_password(self._service, key)
            except PasswordDeleteError:
                log.info("There was no such entry in %s", self.name)

        self._ask(forget)

    def _ask(self, question: Callable[[], T]) -> T:
        """Ask in a thread: a locked store waits for its owner, and may do so for ever."""
        answers: list[T] = []
        errors: list[Exception] = []

        def ask() -> None:
            try:
                answers.append(question())
            except Exception as error:  # The library has many, and its backends have their own.
                errors.append(error)

        thread = threading.Thread(target=ask, name="credential store", daemon=True)
        thread.start()
        thread.join(_PATIENCE_S)
        if answers:
            return answers[0]
        # The type only: a message might quote what was to be stored.
        reason = f" ({type(errors[0]).__name__})" if errors else ", so it may be locked"
        log.warning("%s refused%s", self.name, reason)
        who = f"{self.name[0].upper()}{self.name[1:]}"
        raise KeyStoreError(
            f"{who} did not answer{reason}. Unlock it and try again, or give the key in an "
            "environment variable."
        )


def system_vault(folder: Path) -> KeyVault | None:
    """Return the credential store of this system, or ``None`` if it has none we can use.

    Every data ``folder`` has keys of its own.
    """
    if os.environ.get(SWITCH, "").strip().lower() in {"off", "0", "no", "none", "false"}:
        return None
    module, kind, name = _STORES.get(sys.platform, _LINUX)
    try:
        backend = getattr(import_module(module), kind)
        if backend.priority <= 0:
            return None
        return SystemVault(backend(), name, _service_name(folder.resolve()))
    except Exception as error:  # No bus, no service, no library: all the same to us.
        log.info("No credential store: %s", type(error).__name__)
        return None


def _service_name(folder: Path) -> str:
    """Return what the entries are filed under, as their owner sees it there."""
    return "Recitara" if folder == user_data_path("recitara").resolve() else f"Recitara ({folder})"
