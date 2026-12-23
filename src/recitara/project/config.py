"""The user's defaults and keys, in one private file.

Keys go in and never come out: they are not part of any answer, log line or ``repr``.
"""

import re
from collections.abc import Collection, Mapping
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, field_serializer

from recitara.contract.services import KEY_IS_SET, Preferences
from recitara.paths import config_file
from recitara.ports import RecitaraError
from recitara.project.files import exclusive, read_replaceable, write_atomically
from recitara.surroundings import environment

_KEY_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*(\.[a-z0-9_]+)?")


class UserConfig(Preferences):
    """Preferences plus keys. Only ``ConfigStore`` handles this; it is never sent out.

    A key is named after its service (``anthropic``, ``elevenlabs``), with a field after a
    dot where one value is not enough (``azure.region``).
    """

    keys: dict[str, SecretStr] = Field(default_factory=dict)

    @field_serializer("keys", when_used="json")
    def _reveal_for_the_file(self, keys: dict[str, SecretStr]) -> dict[str, str]:
        return {name: key.get_secret_value() for name, key in keys.items()}


class ConfigStore:
    """Reads and writes ``config.json``; keys may also come from the environment."""

    def __init__(self, path: Path | None = None, environ: Mapping[str, str] | None = None) -> None:
        self._path = path or config_file()
        self._own_environ = environ

    @property
    def _environ(self) -> Mapping[str, str]:
        return environment() if self._own_environ is None else self._own_environ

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
            # The message must not quote the file: it holds keys.
            where = ".".join(str(part) for part in error.errors()[0]["loc"]) or "not valid JSON"
            raise RecitaraError(
                f"The configuration file {self._path} is damaged ({where}). Fix or delete it."
            ) from None

    def update(
        self, preferences: Preferences | None = None, keys: Mapping[str, str] | None = None
    ) -> UserConfig:
        """Store new preferences and keys.

        A key given as ``"set"`` is left alone, so that a client can send back what it
        got; an empty one is forgotten.
        """
        lock = self._path.with_name(".config.lock")
        with exclusive(lock, wait_s=10, busy="The configuration is in use. Please try again."):
            current = self.load()
            stored = dict(current.keys)
            for name, value in (keys or {}).items():
                if not _KEY_NAME.fullmatch(name):
                    raise RecitaraError(f"“{name}” is not a name for a key.")
                if not value.strip():
                    stored.pop(name, None)
                elif value != KEY_IS_SET:
                    stored[name] = SecretStr(value.strip())
            chosen = preferences or current
            fields = {name: getattr(chosen, name) for name in Preferences.model_fields}
            updated = UserConfig(**fields, keys=stored)
            write_atomically(self._path, updated.model_dump_json(indent=2).encode(), private=True)
        return updated

    def key(self, name: str) -> str:
        """Return a key, or ``""``.

        ``RECITARA_<NAME>_API_KEY`` beats the stored key, because somebody set it for us.
        The stored key beats ``<NAME>_API_KEY``, which may be meant for other programs.
        """
        variable = re.sub(r"[^A-Z0-9]+", "_", name.upper())
        if "." not in name:
            variable += "_API_KEY"
        if value := self._environ.get(f"RECITARA_{variable}", ""):
            return value
        stored = self.load().keys.get(name)
        return stored.get_secret_value() if stored else self._environ.get(variable, "")

    def stored_keys_of(self, service: str) -> dict[str, str]:
        """Return every value stored for a service, by field; a bare key is ``api_key``."""
        return {
            name.partition(".")[2] or "api_key": key.get_secret_value()
            for name, key in self.load().keys.items()
            if name == service or name.startswith(f"{service}.")
        }

    def known_keys(self, names: Collection[str]) -> dict[str, str]:
        """Say for each name whether there is a key, without giving it away."""
        everything = sorted({*names, *self.load().keys})
        return {name: KEY_IS_SET if self.key(name) else "" for name in everything}
