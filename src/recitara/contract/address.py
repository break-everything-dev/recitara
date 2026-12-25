"""How a client finds the service: a file in the data folder that only its owner can read.

The file outlives a service that crashed, and then any program on this computer, also one of
another user, may get the port it names. So before a client says anything worth hearing, such as
the keys of the user, whoever answers there has to prove that they know the token, without being
told it.
"""

import hashlib
import hmac
from functools import cache
from pathlib import Path

from pydantic import Field

from recitara.domain.base import Model

CHALLENGE_HEADER = "X-Recitara-Challenge"
"""Any text nobody can foresee. The answer has the proof for it, even without a token."""
PROOF_HEADER = "X-Recitara-Proof"


class Address(Model):
    """Where the service of a data folder listens, and what to say at the door."""

    pid: int
    port: int
    token: str = Field(repr=False)
    version: str
    language: str = Field(
        default="", description="Digest of all that can be asked and answered, see `language`"
    )

    @property
    def url(self) -> str:
        """Base address for requests."""
        return f"http://127.0.0.1:{self.port}"


@cache
def language() -> str:
    """Return a digest of everything that a client can ask and the service can answer.

    Whoever works from a copy of the source gets new code long before it has a new version number.
    A client and a service with the same number may then no longer understand each other.
    """
    package = Path(__file__).parents[1]
    digest = hashlib.sha256()
    for folder in ("contract", "domain", "service/routes"):
        for file in sorted((package / folder).rglob("*.py")):
            digest.update(file.read_bytes())
    return digest.hexdigest()


def proof(token: str, challenge: str) -> str:
    """Return what only somebody who knows the token can say to a challenge."""
    return hmac.new(token.encode(), challenge.encode(), hashlib.sha256).hexdigest()
