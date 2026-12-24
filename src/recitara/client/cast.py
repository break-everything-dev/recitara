"""The characters of a project and their voices."""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from recitara.client.calls import Calls, Versioned, at
from recitara.client.projects import whole
from recitara.contract.casts import MergeReport
from recitara.contract.projects import LocalFile
from recitara.contract.requests import (
    AuditionRequest,
    FileRequest,
    ImportFromRequest,
    MergeRequest,
    NewCharacterRequest,
)
from recitara.domain.cast import Cast, Character
from recitara.domain.delivery import Delivery


@dataclass(frozen=True, slots=True)
class Audition:
    """What a voice says, and how it sounds."""

    text: str
    wav: bytes


class CastCalls(Calls):
    """``/api/projects/{id}/cast``."""

    def cast(self, project: str) -> Versioned[Cast]:
        """Return the cast. Its version also goes for a change to any one character."""
        return self._get_versioned(Cast, at("projects", project, "cast"))

    def replace_cast(
        self, project: str, cast: Cast, *, based_on: str | None = None
    ) -> Versioned[Cast]:
        """Store an edited cast."""
        return self._change("PUT", Cast, at("projects", project, "cast"), cast, based_on)

    def add_character(self, project: str, request: NewCharacterRequest) -> Versioned[Character]:
        """Add somebody whom the reading missed. They get a voice, and the line if one is named."""
        return self._change("POST", Character, at("projects", project, "cast"), request, None)

    def merge_characters(self, project: str, *, keep: str, absorb: str) -> Cast:
        """Join two entries that are the same person."""
        path = at("projects", project, "cast", "merge")
        return self._send("POST", Cast, path, MergeRequest(keep=keep, absorb=absorb))

    def character(self, project: str, character: str) -> Versioned[Character]:
        """Return one character."""
        return self._get_versioned(Character, at("projects", project, "cast", character))

    def replace_character(
        self, project: str, character: Character, *, based_on: str | None = None
    ) -> Versioned[Character]:
        """Store an edited character. A changed description gets a new voice, unless locked."""
        path = at("projects", project, "cast", character.id)
        return self._change("PUT", Character, path, character, based_on)

    def recast(self, project: str, character: str) -> Versioned[Character]:
        """Choose another voice that fits the same description."""
        path = at("projects", project, "cast", character, "recast")
        return self._change("POST", Character, path, None, None)

    def audition(
        self,
        project: str,
        character: str,
        *,
        text: str = "",
        phase: int | None = None,
        delivery: Delivery | None = None,
    ) -> Audition:
        """Hear a character say ``text``, or else one of their own lines."""
        request = AuditionRequest(text=text, phase=phase, delivery=delivery)
        path = at("projects", project, "cast", character, "audition")
        answer = self._ask("POST", path, body=request)
        return Audition(unquote(answer.headers["X-Recitara-Text"]), answer.content)

    def export_cast(self, project: str, file: Path | str) -> LocalFile:
        """Write the cast to a file for another book."""
        path = at("projects", project, "cast", "export")
        return self._send("POST", LocalFile, path, FileRequest(path=whole(file)))

    def import_cast(self, project: str, file: Path | str) -> MergeReport:
        """Bring in the cast of another book from a file."""
        path = at("projects", project, "cast", "import")
        return self._send("POST", MergeReport, path, FileRequest(path=whole(file)))

    def import_cast_from(self, project: str, other: str) -> MergeReport:
        """Bring in the cast of another project."""
        path = at("projects", project, "cast", "import-from")
        return self._send("POST", MergeReport, path, ImportFromRequest(project_id=other))
