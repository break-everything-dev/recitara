"""How a client finds the service: a file in the data folder that only its owner can read."""

from pydantic import Field

from recitara.domain.base import Model


class Address(Model):
    """Where the service of a data folder listens, and what to say at the door."""

    pid: int
    port: int
    token: str = Field(repr=False)
    version: str

    @property
    def url(self) -> str:
        """Base address for requests."""
        return f"http://127.0.0.1:{self.port}"
