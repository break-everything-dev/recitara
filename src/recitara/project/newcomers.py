"""Adding somebody whom the reading missed."""

from contextlib import suppress

from recitara.analysis.names import slug
from recitara.contract.casts import GROWN_UP, VoiceKind
from recitara.contract.errors import InvalidChangeError
from recitara.contract.requests import NewCharacterRequest
from recitara.domain.cast import Cast, Character, CharacterRole
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import Gender, VoiceDesign
from recitara.ports import EngineUnavailableError
from recitara.project.casts import Casts, require_cast, require_character
from recitara.project.scripts import Scripts, require_segment
from recitara.project.workspace import Workspace

_GENDERS = {VoiceKind.MAN: Gender.MALE, VoiceKind.WOMAN: Gender.FEMALE}
_A_CHILD = 9


class Newcomers:
    """The use case for a character of whom only the user knows."""

    def __init__(self, workspace: Workspace, casts: Casts, scripts: Scripts) -> None:
        self._ws = workspace
        self._casts = casts
        self._scripts = scripts

    def add(self, project_id: str, request: NewCharacterRequest) -> Character:
        """Add somebody, give them their line, and find them a voice.

        In this order, because an engine may take its time over a voice. What the user said
        stands in the script by then.
        """
        name = " ".join(request.name.split())
        if not name:
            raise InvalidChangeError("Everybody needs a name.")
        design = _design(request)
        project = self._ws.store.open(project_id)
        if line := request.line:
            # Asked first: nobody should join the cast for a line that is not there.
            require_segment(self._scripts.get(project_id, line.chapter), line.segment)
        with project.changing():
            cast = require_cast(project)
            _require_unknown(cast, name)
            added = self._ws.tools.design_voice(
                Character(
                    id=slug(name, {character.id for character in cast.characters}),
                    name=name,
                    role=CharacterRole.MINOR,
                    design=design,
                )
            )
            project.save_cast(cast.replace(added))
        if line:
            self._scripts.update_segment(project_id, line.chapter, line.segment, speaker=added.id)
        with suppress(EngineUnavailableError):  # Then all get a voice once there is an engine.
            self._casts.voice_everyone(project_id)
        return require_character(self._casts.get(project_id), added.id)


def _require_unknown(cast: Cast, name: str) -> None:
    for character in cast.characters:
        if name.casefold() in {known.casefold() for known in (character.name, *character.aliases)}:
            also = "" if character.name.casefold() == name.casefold() else f" as {character.name}"
            raise InvalidChangeError(f"“{name}” is in the cast already{also}.")


def _design(request: NewCharacterRequest) -> VoiceDesign:
    """Write down what the user said. Casting infers the rest from it, and from the name."""
    said: dict[str, Attributed[Gender] | Attributed[int]] = {}
    if gender := _GENDERS.get(request.voice):
        said["gender"] = Attributed(value=gender, basis=Basis.USER, confidence=1.0)
    child = request.voice is VoiceKind.CHILD
    if request.age is not None:
        if child and request.age >= GROWN_UP:
            raise InvalidChangeError(f"Somebody of {request.age} is not a child any more.")
        said["age"] = Attributed(value=request.age, basis=Basis.USER, confidence=1.0)
    elif child:
        why = "You said that this is a child."
        said["age"] = Attributed(value=_A_CHILD, basis=Basis.INFERRED, reason=why)
    return VoiceDesign().model_copy(update=said)
