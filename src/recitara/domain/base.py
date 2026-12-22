"""Shared base class for every persisted value in Recitara."""

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    """Immutable, strict value object.

    Everything on disk and on the wire derives from this. Values are never mutated in
    place: use ``model_copy(update=...)`` and save the result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
