"""Names for the state of something, by which both sides notice that somebody else was faster."""

import hashlib

from recitara.domain.base import Model


def version_of(value: Model) -> str:
    """Return a short name for exactly this content.

    The service sends it along as ``ETag``. A client that has the value can work it out, too: that
    of one character, for instance, out of a whole cast.
    """
    return hashlib.sha256(value.model_dump_json().encode()).hexdigest()[:20]
