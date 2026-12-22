"""What a merge of two casts did."""

from enum import StrEnum

from recitara.domain.base import Model


class MergeAction(StrEnum):
    """What happened to a character when two casts met."""

    REUSED = "reused"
    """Same person, same voice."""
    NEW_VOICE = "new_voice"
    """Same person, but the voice has to be designed again."""
    ADDED = "added"
    """New in this book."""
    KEPT = "kept"
    """Left as it was: a voice the user chose, or somebody who is only in the earlier book."""


class MergeEntry(Model):
    """One line of the merge report."""

    character_id: str
    name: str
    action: MergeAction
    matched_with: str = ""
    note: str = ""


class MergeReport(Model):
    """What an import did, for the user to check."""

    entries: tuple[MergeEntry, ...] = ()
