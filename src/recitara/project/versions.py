"""Notices when two people, or two tabs, change the same thing."""

import hashlib
from collections.abc import Collection

from recitara.contract.errors import ChangedMeanwhileError
from recitara.domain.base import Model

Expected = Collection[str] | None
"""Versions a change is based on. ``None`` means that nobody asked for the comparison."""


def version_of(value: Model) -> str:
    """Return a short name for exactly this content."""
    return hashlib.sha256(value.model_dump_json().encode()).hexdigest()[:20]


def require_unchanged(what: str, expected: Expected, *current: Model) -> None:
    """Raise unless one of the ``current`` values is what the change is based on.

    Call it while holding the project's edit lock, or somebody may slip in between.
    """
    if expected is None or "*" in expected:
        return
    if not {version_of(value) for value in current} & set(expected):
        raise ChangedMeanwhileError(
            f"{what} was changed somewhere else in the meantime. Reload to see it as it is now, "
            "then make your change again."
        )
