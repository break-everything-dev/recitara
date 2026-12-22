"""Failures of the use cases, and how any failure is told to the user."""

import errno

from recitara.ports import RecitaraError


class NotFoundError(RecitaraError):
    """The project, chapter, character or file does not exist."""


class BusyError(RecitaraError):
    """Somebody else is working on the same thing right now."""


class InvalidChangeError(RecitaraError):
    """The change would break the project, for instance leave text unspoken."""


class ChangedMeanwhileError(RecitaraError):
    """Somebody else changed the same thing first."""


class NotReadyError(RecitaraError):
    """An earlier step has to be done first."""


class BrokenProjectError(RecitaraError):
    """The project folder cannot be read."""


def explain(error: BaseException) -> str | None:
    """Return a sentence for the user, or ``None`` if the error is a bug of ours."""
    if isinstance(error, RecitaraError):
        return str(error)
    if isinstance(error, OSError) and error.errno in {errno.ENOSPC, errno.EDQUOT}:
        return "The disk is full. Free some space and start again: finished work is kept."
    if isinstance(error, PermissionError) and error.filename:
        return f"No permission to use {error.filename}."
    if isinstance(error, MemoryError):
        return "The computer ran out of memory. Try a lighter speech engine or a smaller model."
    return None
