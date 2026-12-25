"""What can go wrong, in terms that survive the way from the service to a client."""

import errno

from recitara.domain.base import Model
from recitara.ports import EngineUnavailableError, LanguageModelError, RecitaraError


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


class NoKeyStoreError(RecitaraError):
    """The system has no credential store, so a key could only be kept in a file."""


class BugError(RecitaraError):
    """A mistake in Recitara itself. The message says where the log has details."""


_KINDS: dict[str, type[RecitaraError]] = {
    "not_found": NotFoundError,
    "busy": BusyError,
    "invalid": InvalidChangeError,
    "changed_meanwhile": ChangedMeanwhileError,
    "not_ready": NotReadyError,
    "broken_project": BrokenProjectError,
    "no_key_store": NoKeyStoreError,
    "engine_unavailable": EngineUnavailableError,
    "language_model": LanguageModelError,
    "bug": BugError,
    "failed": RecitaraError,
}


class ErrorMessage(Model):
    """What went wrong and, where possible, what to do."""

    detail: str
    kind: str = "failed"

    @classmethod
    def of(cls, error: RecitaraError) -> "ErrorMessage":
        """Describe an error for the wire."""
        kind = next(name for name, type_ in _KINDS.items() if isinstance(error, type_))
        return cls(detail=str(error), kind=kind)

    def error(self) -> RecitaraError:
        """Return the error this describes. A kind only a newer service knows is a plain one."""
        return _KINDS.get(self.kind, RecitaraError)(self.detail)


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
