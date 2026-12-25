"""Credential stores for tests. The real one belongs to whoever runs them."""

from pathlib import Path

from recitara.project.vault import KeyStoreError


class Drawer:
    """Keeps secrets in memory, like a credential store that is open."""

    name = "the drawer"

    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.asked: list[str] = []
        self.locked = False

    def wake(self) -> None:
        if self.locked:
            raise KeyStoreError("The drawer is locked.")

    def get(self, key: str) -> str:
        self.asked.append(key)
        return self.secrets.get(key, "")

    def put(self, key: str, secret: str) -> None:
        self.secrets[key] = secret

    def drop(self, key: str) -> None:
        self.secrets.pop(key, None)

    def __call__(self, folder: Path) -> "Drawer":
        """Be what is found for any data folder."""
        return self
