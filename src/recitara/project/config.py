"""The user's defaults in one private file, and their keys in the credential store of the system.

Keys go in and never come out: they are not part of any answer, log line or ``repr``. The file
holds only their names. Where there is no credential store it holds the keys as well, but only if
the user agreed to that.
"""

import re
from collections.abc import Callable, Collection, Mapping
from contextlib import AbstractContextManager
from functools import cached_property
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, field_serializer

from recitara.contract.errors import NoKeyStoreError
from recitara.contract.services import KEY_IS_SET, Preferences
from recitara.files import exclusive, read_replaceable, write_atomically
from recitara.paths import config_file
from recitara.ports import RecitaraError
from recitara.project.vault import KeyStoreError, KeyVault, system_vault
from recitara.surroundings import environment

_KEY_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*(\.[a-z0-9_]+)?")


class UserConfig(Preferences):
    """Preferences plus keys. Only ``ConfigStore`` handles this; it is never sent out.

    A key is named after its service (``anthropic``, ``elevenlabs``), with a field after a
    dot where one value is not enough (``azure.region``).
    """

    keys: dict[str, SecretStr] = Field(default_factory=dict)
    """Those that lie in the file itself."""
    keys_in_store: tuple[str, ...] = ()
    """Names of those that the credential store of the system keeps."""
    key_changes: int = 0
    """Counts them, so that everybody who holds a key notices that it was replaced."""

    @field_serializer("keys", when_used="json")
    def _reveal_for_the_file(self, keys: dict[str, SecretStr]) -> dict[str, str]:
        return {name: key.get_secret_value() for name, key in keys.items()}

    @property
    def key_names(self) -> set[str]:
        """Every key there is, wherever it is kept."""
        return {*self.keys, *self.keys_in_store}


class ConfigStore:
    """Reads and writes ``config.json``; keys may also come from the environment."""

    def __init__(
        self,
        path: Path | None = None,
        environ: Mapping[str, str] | None = None,
        find_vault: Callable[[Path], KeyVault | None] | None = None,
    ) -> None:
        self._path = path or config_file()
        self._own_environ = environ
        self._find_vault = find_vault or system_vault
        self._remembered: tuple[tuple[int, ...], dict[str, str]] = ((), {})

    @property
    def _environ(self) -> Mapping[str, str]:
        return environment() if self._own_environ is None else self._own_environ

    @cached_property
    def _vault(self) -> KeyVault | None:
        return self._find_vault(self._path.parent)

    @property
    def key_store(self) -> str:
        """What keeps the keys, or ``""`` if this computer has no credential store."""
        return self._vault.name if self._vault else ""

    def keys_to_move(self) -> tuple[str, ...]:
        """Return the names of keys that lie in the file although there is a better place."""
        return tuple(sorted(self.load().keys)) if self._vault else ()

    def version(self) -> tuple[int, ...]:
        """Return something that differs whenever the file does, whoever wrote it."""
        try:
            info = self._path.stat()
        except FileNotFoundError:
            return ()
        return info.st_mtime_ns, info.st_size, info.st_ino

    def load(self) -> UserConfig:
        """Return the stored configuration, or the defaults."""
        if not self._path.exists():
            return UserConfig()
        try:
            return UserConfig.model_validate_json(read_replaceable(self._path))
        except ValidationError as error:
            # The message must not quote the file: it may hold keys.
            where = ".".join(str(part) for part in error.errors()[0]["loc"]) or "not valid JSON"
            raise RecitaraError(
                f"The configuration file {self._path} is damaged ({where}). Fix or delete it."
            ) from None

    def update(
        self,
        preferences: Preferences | None = None,
        keys: Mapping[str, str] | None = None,
        *,
        keys_in_file: bool = False,
    ) -> UserConfig:
        """Store new preferences and keys.

        A key given as ``"set"`` is left alone, so that a client can send back what it
        got; an empty one is forgotten. Without a credential store, or if it does not answer, a
        new key is refused, unless the user agreed to ``keys_in_file``.
        """
        given = {name: value.strip() for name, value in (keys or {}).items()}
        for name in given:
            if not _KEY_NAME.fullmatch(name):
                raise RecitaraError(f"“{name}” is not a name for a key.")
        given = {name: value for name, value in given.items() if value != KEY_IS_SET}
        if any(given.values()) and not (self._vault or keys_in_file):
            raise NoKeyStoreError(
                "This computer has no credential store that Recitara can use, so the key could "
                "only be kept in a file. Agree to that, or give the key in an environment variable."
            )
        vault = self._awake(keys_in_file) if self._concerns_the_store(given) else None
        with self._locked():
            current = self.load()
            chosen = preferences or current
            fields = {name: getattr(chosen, name) for name in Preferences.model_fields}
            changed = current.model_copy(update=fields)
            return self._write(_with_keys(changed, given, vault) if given else changed)

    def move_keys(self) -> tuple[str, ...]:
        """Move keys that lie in the file into the credential store. Return their names.

        They got there while there was no such store, or before we used one.
        """
        if not self.load().keys or (vault := self._awake()) is None:
            return ()
        with self._locked():
            current = self.load()
            lying = {name: key.get_secret_value() for name, key in current.keys.items()}
            self._write(_with_keys(current, lying, vault))
        return tuple(sorted(lying))

    def forget_keys(self) -> tuple[str, ...]:
        """Delete every key, wherever it is kept. Return their names."""
        names = tuple(sorted(self.load().key_names))
        if names:
            self.update(keys=dict.fromkeys(names, ""))
        return names

    def _locked(self) -> AbstractContextManager[object]:
        lock = self._path.with_name(".config.lock")
        return exclusive(lock, wait_s=10, busy="The configuration is in use. Please try again.")

    def _concerns_the_store(self, changed: Mapping[str, str]) -> bool:
        kept_there = self.load().keys_in_store if changed else ()
        return any(value or name in kept_there for name, value in changed.items())

    def _awake(self, keys_in_file: bool = False) -> KeyVault | None:
        """Return the credential store once it answers.

        It may have to ask its owner first, and that can take until they are back. So this comes
        before anything is locked: nobody else has to wait.
        """
        if self._vault is not None:
            try:
                self._vault.wake()
            except KeyStoreError:
                if not keys_in_file:
                    raise
                return None
        return self._vault

    def _write(self, config: UserConfig) -> UserConfig:
        write_atomically(self._path, config.model_dump_json(indent=2).encode(), private=True)
        return config

    def _stored(self, name: str) -> str:
        """Return a key that the user gave us, from wherever it is kept.

        What the credential store said is remembered until the file changes: it may ask its owner
        every time.
        """
        version = self.version()
        config = self.load()
        if name in config.keys:
            return config.keys[name].get_secret_value()
        if name not in config.keys_in_store:
            return ""
        if self._remembered[0] != version:
            self._remembered = (version, {})
        known = self._remembered[1]
        if name not in known:
            if self._vault is None:
                raise KeyStoreError(
                    f"The key for {name} is in a credential store that is out of reach from here. "
                    f"Give it as {self._variables(name)[0]}, or store it again."
                )
            known[name] = self._vault.get(name)
        return known[name]

    def _variables(self, name: str) -> tuple[str, str]:
        """Return the environment variable meant for us, and the one that others use as well."""
        variable = re.sub(r"[^A-Z0-9]+", "_", name.upper())
        if "." not in name:
            variable += "_API_KEY"
        return f"RECITARA_{variable}", variable

    def key(self, name: str) -> str:
        """Return a key, or ``""``.

        ``RECITARA_<NAME>_API_KEY`` beats the stored key, because somebody set it for us.
        The stored key beats ``<NAME>_API_KEY``, which may be meant for other programs.
        """
        ours, others = self._variables(name)
        return self._environ.get(ours, "") or self._stored(name) or self._environ.get(others, "")

    def has_key(self, name: str) -> bool:
        """Whether there is a key, without asking the credential store for it."""
        around = any(self._environ.get(variable) for variable in self._variables(name))
        return around or name in self.load().key_names

    def stored_keys_of(self, service: str) -> dict[str, str]:
        """Return every value stored for a service, by field; a bare key is ``api_key``."""
        return {
            name.partition(".")[2] or "api_key": self._stored(name)
            for name in sorted(self.load().key_names)
            if name == service or name.startswith(f"{service}.")
        }

    def known_keys(self, names: Collection[str]) -> dict[str, str]:
        """Say for each name whether there is a key, without giving it away."""
        everything = sorted({*names, *self.load().key_names})
        return {name: KEY_IS_SET if self.has_key(name) else "" for name in everything}


def _with_keys(
    config: UserConfig, changed: Mapping[str, str], vault: KeyVault | None
) -> UserConfig:
    """Put changed keys where they belong, and note in ``config`` where that is."""
    in_file, in_store = dict(config.keys), set(config.keys_in_store)
    for name, value in changed.items():
        if value and vault:
            vault.put(name, value)
            in_store.add(name)
            in_file.pop(name, None)
        elif value:
            in_file[name] = SecretStr(value)
            in_store.discard(name)
        else:
            if name in in_store:
                _drop(name, vault)
            in_store.discard(name)
            in_file.pop(name, None)
    return config.model_copy(
        update={
            "keys": in_file,
            "keys_in_store": tuple(sorted(in_store)),
            "key_changes": config.key_changes + 1,
        }
    )


def _drop(name: str, vault: KeyVault | None) -> None:
    if vault is None:
        raise KeyStoreError(
            f"The key for {name} is in the credential store of your system, which cannot be "
            "reached from here, so it was not deleted. Try again in a session with a desktop, and "
            "without RECITARA_KEY_STORE=off."
        )
    vault.drop(name)
