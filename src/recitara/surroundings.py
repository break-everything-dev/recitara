"""Environment variables, seen from where the one who asked for something is.

In the background service that is not the service's own environment: a client may lend it
variables for one request and the job that comes of it. They travel in a context variable, so
that two jobs with different keys cannot mix them up, and nothing has to clean up after them.
Threads do not inherit it: whoever starts one for a job runs it in ``copy_context()``.
"""

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

_lent: ContextVar[Mapping[str, str] | None] = ContextVar("lent_environment", default=None)


def environment() -> Mapping[str, str]:
    """Return our own environment, with what was lent on top."""
    lent = _lent.get()
    return {**os.environ, **lent} if lent else os.environ


@contextmanager
def lending(variables: Mapping[str, str]) -> Iterator[None]:
    """Let everything inside the block see ``variables`` in the environment."""
    token = _lent.set(variables)
    try:
        yield
    finally:
        _lent.reset(token)
