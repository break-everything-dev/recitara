"""Changes that name only what they change."""

from typing import TypeVar

from recitara.domain.base import Model

M = TypeVar("M", bound=Model)


def merged(before: M, patch: M) -> M:
    """Return ``before`` with whatever is set in ``patch``, at any depth.

    That is what the service makes of a ``PATCH``, and shows a change before it has answered.
    """
    changes = {}
    for name in patch.model_fields_set:
        new, old = getattr(patch, name), getattr(before, name)
        both = isinstance(new, Model) and isinstance(old, Model)
        changes[name] = merged(old, new) if both else new
    return before.model_copy(update=changes)
