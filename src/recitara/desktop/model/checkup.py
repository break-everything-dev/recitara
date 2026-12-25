"""Whether everything is in place, and where in the window to do something about it."""

from collections.abc import Sequence
from typing import Any

from recitara.contract.checkup import Condition, Finding, Part
from recitara.contract.wording.format import capitalise

_NAMES = {
    Part.FFMPEG: "The program ffmpeg, which writes the files",
    Part.ENGINES: "Speech engines",
    Part.LISTENING: "The listening model, which checks the recording",
    Part.READER: "The language model for the first reading",
    Part.INTERNET: "The internet",
    Part.DISK: "Space on the disk",
    Part.BOOKS: "Your books",
}
_WAYS = {
    Part.ENGINES: ("See the voices", "voices"),
    Part.READER: ("Choose who reads", "reading"),
    Part.INTERNET: ("See the settings", "internet"),
}
"""What a button says if something is amiss, and the group of the settings it leads to."""
_IN_ADVANCE = ("Download it in advance", "internet")
_FETCHED = {Part.ENGINES, Part.LISTENING}
_ONLY_IN_A_TERMINAL = {Part.LISTENING, Part.INTERNET}
"""The window has no way of its own to install a library or to change the environment."""


def rows(findings: Sequence[Finding]) -> list[dict[str, Any]]:
    """Return the findings as the page shows them."""
    return [_row(finding) for finding in findings]


def _row(finding: Finding) -> dict[str, Any]:
    amiss = finding.condition is not Condition.OK
    way, group = _WAYS.get(finding.part, ("", "")) if amiss else ("", "")
    if not amiss and finding.part in _FETCHED and finding.remedy:
        way, group = _IN_ADVANCE
    detail = capitalise(finding.detail)
    if amiss and finding.part in _ONLY_IN_A_TERMINAL:
        detail = f"{detail} {finding.remedy}".rstrip()
    return {
        "part": finding.part.value,
        "name": _NAMES[finding.part],
        "condition": "unknown" if finding.not_asked else finding.condition.value,
        "detail": detail,
        "way": way,
        "group": group,
        "notAsked": finding.not_asked,
    }


def verdict(findings: Sequence[Finding]) -> str:
    """Say in a sentence what came of it."""
    conditions = [finding.condition for finding in findings]
    if Condition.PROBLEM in conditions:
        return "Something is missing. No audiobook can be made before that is put right."
    if Condition.ADVICE in conditions:
        return "Audiobooks can be made. Something could still be better."
    if any(finding.not_asked for finding in findings):
        return "Everything on this computer is in place."
    return "Everything is in place."
