"""Finds out where a paragraph plays, by weighing the words for places and their furniture."""

import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from recitara.analysis.rules.places import PLACES, Place

ENOUGH = 3.0
"""Weight from which a paragraph settles the place: one "into the forest", or the forest and
its ferns."""
_UNREAL = re.compile(
    # Said of what is not there now: denied, imagined, compared, planned, remembered.
    r"\b(?:no|not|never|without|nor|if|like|as|though|would|could|should|might|must|shall|will|"
    r"thought|imagined|dreamed|dreamt|remembered|expected|hoped|feared|had|heard of|used to|"
    r"sooner|than)\b[^.,;:!?—–]{0,40}$",
    re.IGNORECASE,
)
_BEING_THERE = re.compile(
    r"(?:\b(?:in|into|inside|within|through|across|among|amid|along|down|up|entered|(?<!out )on|"
    r"(?:back|came|went|got|retired|returned|come) to)\s+(?:[\w'’-]+\s+){0,4}"
    r"|(?:^|[.!?][\"”’']*\s+)(?:The|This)\s+(?:[\w'’-]+\s+){0,2})$",
    re.IGNORECASE,
)
_LOOK_BACK = 60
_SPOKEN = 0.5
"""People talk about where they are, but also about where they are not."""


@dataclass(frozen=True, slots=True)
class Clue:
    """How strongly a text points at a place, and the best words for it (offsets)."""

    place: Place
    weight: float
    start: int
    end: int


def is_unreal(text: str, start: int) -> bool:
    """Whether what is mentioned at ``start`` is denied, compared, planned or remembered.

    Only the same clause counts: in "The rain had stopped, and an owl hooted" the owl is real.
    """
    return _UNREAL.search(text, max(0, start - _LOOK_BACK), start) is not None


def clues(text: str, narration: str, start: int, end: int) -> dict[str, Clue]:
    """What the characters from ``start`` to ``end`` say about the place, by setting.

    ``narration`` is the same text with everything spoken blanked out.
    """
    found: dict[str, Clue] = {}
    for place in PLACES:
        weight = 0.0
        best = (0.0, start, start)
        things: set[str] = set()
        for pattern in (place.name, place.things):
            for match in pattern.finditer(text, start, end) if pattern else ():
                word = match.group().lower()
                if is_unreal(text, match.start()) or word in things:
                    continue
                if pattern is place.things:
                    things.add(word)
                    value = 1.0
                else:
                    before = text[max(0, match.start() - _LOOK_BACK) : match.start()]
                    value = 3.0 if _BEING_THERE.search(before) else 2.0
                if narration[match.start()].isspace():
                    value *= _SPOKEN
                weight += value
                best = max(best, (value, match.start(), match.end()))
        if weight:
            found[place.setting] = Clue(place, weight, best[1], best[2])
    return found


def settled(here: Mapping[str, Clue], now: Place | None) -> Clue | None:
    """The new place this paragraph moves to, or ``None`` if nobody goes anywhere."""
    if not here:
        return None
    # "Through the hall into the library": the later one is where they end up.
    best = max(here.values(), key=lambda clue: (clue.weight, clue.start))
    if best.weight < ENOUGH or (now is not None and best.place.setting == now.setting):
        return None
    if now is not None and now.setting in here and here[now.setting].weight >= best.weight:
        return None
    return best


def altogether(paragraphs: list[dict[str, Clue]]) -> dict[str, Clue]:
    """Add up the clues of several paragraphs."""
    weights: defaultdict[str, float] = defaultdict(float)
    best: dict[str, Clue] = {}
    for here in paragraphs:
        for setting, clue in here.items():
            weights[setting] += clue.weight
            if setting not in best or clue.weight > best[setting].weight:
                best[setting] = clue
    return {
        setting: Clue(clue.place, weights[setting], clue.start, clue.end)
        for setting, clue in best.items()
    }
